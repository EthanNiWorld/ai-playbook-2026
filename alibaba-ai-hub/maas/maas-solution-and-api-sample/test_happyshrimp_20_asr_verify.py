"""用 qwen-audio ASR 回验 HappyShrimp 2.0 成品的实际演唱与歌词一致度。

链路：本地 MP3 → Base64 Data URI → qwen-audio-3.1-asr-flash 同步多模态 HTTP
（POST {base}/api/v1/services/aigc/multimodal-generation/generation，X-DashScope-SSE: disable），
再与原歌词做逐行模糊匹配。

注意（判读边界）：
- 唱歌的 ASR 识别难度高于朗读，且 3.1 带原生转写润色与文本规范化（数字转中文、
  同音字替换如"老登→老灯"），所以匹配率低于 100% 不等于模型唱错；
- 逐行匹配取「字符匹配率」与「拼音匹配率」的较大者：同音/近音（老登↔老灯、君↔军、
  烫↔糖、00后↔零零后、an/ang 等前后鼻音、z/zh 等平翘舌）按拼音视为一致，算过；
  只有读音确实不同的改词（如"庙钟→秒针"）才会拉低匹配率。
  本脚本输出的是"ASR 可回验的一致度"，用于发现整句漏唱/加唱/改词，而非逐字审判。
- 拼音匹配依赖 pypinyin（pip install pypinyin）；未安装时自动退回纯字符匹配并给出提示。
- 密钥与 workspace 域名脱敏输出；ASR 全文与逐行结果落盘到 temp_file/。

用法：
  python test_happyshrimp_20_asr_verify.py --audio temp_file/happyshrimp20_laodeng_nowm.mp3
"""
from __future__ import annotations

import argparse
import base64
import difflib
import json
import re
from pathlib import Path

import requests
from dotenv import dotenv_values

try:
    from pypinyin import lazy_pinyin
except ImportError:  # 未装 pypinyin 时退回纯字符匹配
    lazy_pinyin = None

ASR_MODEL = "qwen-audio-3.1-asr-flash"
GEN_PATH = "/api/v1/services/aigc/multimodal-generation/generation"
SCRIPT_DIR = Path(__file__).resolve().parent

MIME_BY_SUFFIX = {".mp3": "audio/mpeg", ".wav": "audio/wav", ".m4a": "audio/mp4"}

# 数字按中文读音展开，使 "00后" 与 ASR 的 "零零后" 可比
DIGIT_READING = str.maketrans("0123456789", "零一二三四五六七八九")
# 近音归一：平翘舌 z/zh、c/ch、s/sh；前后鼻音 an/ang、en/eng、in/ing（含 i/u 开头的复合韵母）
FUZZY_INITIAL = (("zh", "z"), ("ch", "c"), ("sh", "s"))
FUZZY_FINAL = (("ang", "an"), ("eng", "en"), ("ing", "in"))


def to_pinyin(text: str) -> list[str]:
    """规范化文本 → 近音归一后的无调拼音音节序列（数字先按读音展开）。"""
    syllables = lazy_pinyin(text.translate(DIGIT_READING), errors=lambda s: list(s))
    out = []
    for s in syllables:
        for src, dst in FUZZY_INITIAL:
            if s.startswith(src):
                s = dst + s[len(src) :]
                break
        for src, dst in FUZZY_FINAL:
            if s.endswith(src):
                s = s[: -len(src)] + dst
                break
        out.append(s)
    return out


def find_env() -> Path:
    for parent in Path(__file__).resolve().parents:
        candidate = parent / ".env"
        if candidate.is_file():
            return candidate
    raise SystemExit("未找到 .env")


def mask_url(url: str) -> str:
    return re.sub(r"^(https?://)[^.]+(\.)", r"\1<workspace-id>\2", url or "")


def normalize(text: str) -> str:
    """去标点/空白/标签，统一小写，便于逐行比对。"""
    text = re.sub(r"\[[A-Za-z]+\]", "", text)
    return re.sub(r"[\s，。！？、；：”“‘’（）《》…—·,.!?;:'\"()~_-]", "", text).lower()


def load_reference_lyrics(audio_path: Path) -> str:
    """优先用同目录 _meta.json 里的 lyrics_returned（即模型实际采用的歌词）。"""
    meta = audio_path.with_name(audio_path.stem + "_meta.json")
    if meta.is_file():
        data = json.loads(meta.read_text(encoding="utf-8"))
        if data.get("lyrics_returned"):
            return data["lyrics_returned"]
    from test_happyshrimp_20_song import LYRICS  # 兜底：脚本内原始歌词

    return LYRICS


def best_seq_ratio(line: list | str, full: list | str) -> float:
    """在全文序列中滑窗找该行的最佳匹配率（允许前后错位与少量识别差异）。"""
    if not line:
        return 1.0
    seq_line = list(line)
    seq_full = list(full)
    if line in full:
        return 1.0
    n = len(seq_line)
    best = 0.0
    # 以行长为中心扩展窗口，覆盖插入/删除造成的偏移；步长须为 1，否则会跳过奇数位置的对齐窗口
    for size in {n, n + 4, max(1, n - 4), n + 10}:
        for start in range(0, max(1, len(seq_full) - size + 1)):
            window = seq_full[start : start + size]
            ratio = difflib.SequenceMatcher(None, seq_line, window).ratio()
            if ratio > best:
                best = ratio
        if best > 0.97:
            break
    return best


def line_ratio(line: str, asr_norm: str, asr_pinyin: list | None) -> tuple[float, str]:
    """返回 (匹配率, 判定依据)：字符匹配率与拼音匹配率取较大者，近音算过。"""
    ratio = best_seq_ratio(line, asr_norm)
    basis = "char"
    if asr_pinyin is not None:
        py_ratio = best_seq_ratio(to_pinyin(line), asr_pinyin)
        if py_ratio > ratio:
            return py_ratio, "pinyin"
    return ratio, basis


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--audio", default="temp_file/happyshrimp20_laodeng_nowm.mp3")
    parser.add_argument("--key-env", default="DASHSCOPE_API_KEY_CN_TEST")
    parser.add_argument("--url-env", default="DASHSCOPE_API_KEY_CN_URL")
    parser.add_argument("--model", default=ASR_MODEL)
    args = parser.parse_args()

    audio_path = Path(args.audio)
    if not audio_path.is_absolute():
        audio_path = SCRIPT_DIR / audio_path
    if not audio_path.is_file():
        raise SystemExit(f"音频不存在: {audio_path}")

    env = dotenv_values(find_env())
    api_key = env.get(args.key_env) or ""
    base_url = env.get(args.url_env) or ""
    if not api_key or not base_url:
        raise SystemExit(f"缺少 {args.key_env} 或 {args.url_env}")
    base = re.match(r"^(https?://[^/]+)", base_url).group(1)

    raw = audio_path.read_bytes()
    mime = MIME_BY_SUFFIX.get(audio_path.suffix.lower(), "audio/mpeg")
    fmt = "wav" if audio_path.suffix.lower() == ".wav" else "mp3"
    b64 = base64.b64encode(raw).decode("ascii")
    print(f"音频: {audio_path.name}  {len(raw)/1024/1024:.2f} MB → base64 {len(b64)/1024/1024:.2f} MB")
    print(f"ASR : {args.model} @ {mask_url(base)}")

    payload = {
        "model": args.model,
        "input": {
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"input_audio": {"data": f"data:{mime};base64,{b64}", "format": fmt}}
                    ],
                }
            ]
        },
        "parameters": {"format": fmt, "sample_rate": 44100},
    }
    resp = requests.post(
        base + GEN_PATH,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "X-DashScope-SSE": "disable",
        },
        json=payload,
        timeout=600,
    )
    print(f"HTTP {resp.status_code}")
    if resp.status_code != 200:
        print(resp.text[:600])
        raise SystemExit(1)
    body = resp.json()
    output = body.get("output") or {}
    asr_text = (output.get("text") or "").strip()
    print(f"usage: {json.dumps(body.get('usage') or {}, ensure_ascii=False)}")
    sentences = output.get("sentence")
    if isinstance(sentences, dict):
        print(f"句级时间戳: {len(sentences.get('words') or [])} 个词级条目")

    print("\n=== ASR 转写全文 ===")
    print(asr_text)

    reference = load_reference_lyrics(audio_path)
    lines = [ln.strip() for ln in reference.splitlines() if ln.strip() and not ln.strip().startswith("[")]
    asr_norm = normalize(asr_text)
    if lazy_pinyin is None:
        print("\n提示: 未安装 pypinyin，本次仅按字符匹配（同音/近音不计为一致）。pip install pypinyin")
        asr_pinyin = None
    else:
        asr_pinyin = to_pinyin(asr_norm)
    print(f"\n=== 逐行回验（{len(lines)} 行原歌词）===")
    rows, ratios = [], []
    for ln in lines:
        target = normalize(ln)
        ratio, basis = line_ratio(target, asr_norm, asr_pinyin)
        ratios.append(ratio)
        flag = "✅" if ratio >= 0.9 else ("⚠️" if ratio >= 0.7 else "❌")
        rows.append({"line": ln, "ratio": round(ratio, 3), "basis": basis})
        basis_mark = "近音" if basis == "pinyin" else "    "
        print(f"{flag} {ratio:.2f} {basis_mark}  {ln}")

    fully = sum(1 for r in ratios if r >= 0.9)
    weak = [r for r in rows if r["ratio"] < 0.7]
    print("\n=== 汇总 ===")
    print(f"原歌词字符(规范化): {len(normalize(reference))} | ASR 字符(规范化): {len(asr_norm)}")
    print(f"≥0.90 的行: {fully}/{len(lines)} | 平均匹配率: {sum(ratios)/len(ratios):.3f}")
    print(f"<0.70 需人工听的行: {len(weak)}")
    for r in weak:
        print(f"   - {r['line']} ({r['ratio']})")

    out_json = audio_path.with_name(audio_path.stem + "_asr_verify.json")
    out_json.write_text(
        json.dumps(
            {
                "asr_model": args.model,
                "audio": audio_path.name,
                "usage": body.get("usage"),
                "asr_text": asr_text,
                "line_results": rows,
                "avg_ratio": round(sum(ratios) / len(ratios), 4),
                "lines_ge_090": fully,
                "lines_total": len(lines),
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"\n结果已存 {out_json.name}")


if __name__ == "__main__":
    main()
