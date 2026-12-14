"""逐人身份一致性度量（比 VLM 整体 identity 打分更细）。

为什么需要：eval-based-loop 的 identity 是 1-5 整体打分。2026-12-13 石桥 A/B 实测
「只传全身照」与「加头部近照」两组同为 3 分，测不出差异。本脚本改为逐人对齐：
先为参考图里每个人建档案，再在成片抽帧里逐人定位、判断是否仍是同一人，并把失败
模式拆成「本人漂移 / 与他人互换 / 缺失 / 多出」四类，带时间点。

局限：仍是 VLM 主观判断，判据是文字化的；它比整体打分细，但不等价于专用人脸
embedding。是否真有区分度需要用已知好/坏的成片验证（见 README 的一致性评测口径）。

用法：
  .venv/bin/python scripts/identity_check.py --refs 图1.jpg 图2.jpg --video film.mp4
  .venv/bin/python scripts/identity_check.py --refs ... --video ... --frames 8 --interval 2
"""
import argparse
import json
import math
import os
import subprocess
import sys
import tempfile

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config
from llm_client import Qwen4MaxClient

OUT_DIR = os.path.join(config.PROBES_DIR, "identity")

QUESTION = """你是人物一致性评审员。给你 {n_refs} 张人物参考图（按顺序编号图1..图{n_refs}），
以及一段成片的抽帧网格（{n_frames} 格，按从左到右、从上到下的顺序，每格左上角标了秒数）。

第一步：为参考图里的每个人建立档案（属于哪张图、在图中的位置、发型、服饰、年龄感、脸型特征）。
第二步：在成片抽帧里逐人定位，判断该人是否仍是参考图里的同一个人。

输出严格 JSON（不要 markdown 代码块、不要多余文字）：
{{"people": [{{"ref": "参考图人物描述（如：图1中最左侧齐刘海女孩）",
   "found": true/false, "score": 1-5 或 null,
   "issues": [{{"type": "脸型|发型|服饰|年龄|身份互换",
                "detail": "具体差异", "at": "秒数"}}]}}],
 "swaps": [{{"a": "参考图人物描述", "b": "参考图人物描述", "at": "秒数",
             "detail": "两人的哪些特征对调了"}}],
 "missing": [{{"who": "参考图人物描述", "at": "秒数", "confidence": "high|low"}}],
 "extra": [{{"detail": "该帧里多出来的人长什么样", "at": "秒数", "confidence": "high|low"}}],
 "overall": 1-5}}

时间格式：at 一律填网格左上角标注的秒数（如 0.0s、2.5s、10.0s），不要换算成 mm:ss。

评分口径（逐人）：
5 = 脸型、发型、服饰、年龄感全程一致；
4 = 轻微漂移，仍一眼认得出是同一人；
3 = 明显漂移（如发型变了、脸型趋同），但仍可辨认；
2 = 难以辨认，需要靠服饰才能猜；
1 = 判为不同人。
在成片里找不到该人时 found=false 且 score 给 null。

必须区分两类失败：
- 本人漂移：还是这个人，但特征变了（发型、脸型、年龄感）。
- 身份互换：两个人的特征对调了（A 的发型出现在 B 身上），必须同时写进 swaps。

人数判断（低优先级，只在非常确定时报告，并标 confidence）：
- extra 只在「某一帧里能清楚看到大半身、且与参考阵容任何人都对不上」时才写，confidence=high。
- 半露、背影、被遮挡、与参考阵容某人对得上的人，都不算多出；数不清就不写。
- 不同帧之间人数变化属正常（人可能跑出画面），只有「单帧内」对不上才算问题。
- missing 同理：只在该人本应出现却完全不在画面里时写，并标 confidence。
extra/missing 是信息项，不参与主判定；你的主任务是逐人比对与 swaps。

只报你确实在画面里看到的问题，看不清就给低置信度的描述，不要编造。"""


def extract_frames(video, n_frames, interval, out_dir):
    """均匀抽帧，返回 [(path, 时间秒)]。用 fps 滤镜取时刻约为 k*interval 的帧。"""
    paths = []
    for k in range(n_frames):
        t = round(k * interval, 2)
        p = os.path.join(out_dir, f"f{k:02d}.jpg")
        subprocess.run(["ffmpeg", "-y", "-ss", str(t), "-i", video, "-frames:v", "1",
                        "-vf", "scale=480:-2", p], capture_output=True, timeout=120)
        if os.path.isfile(p):
            paths.append((p, t))
    return paths


def build_grid(frames, out_path, cols=3, cell_w=480):
    """拼抽帧网格并在每格左上角烧时间码（本机 ffmpeg 无 drawtext，用 PIL 画）。"""
    if not frames:
        return None
    imgs = [Image.open(p).convert("RGB") for p, _ in frames]
    cw, ch = cell_w, max(im.height for im in imgs)
    rows = math.ceil(len(imgs) / cols)
    grid = Image.new("RGB", (cw * cols, ch * rows), (20, 20, 20))
    try:
        font = ImageFont.load_default(size=22)
    except TypeError:  # 老版本 Pillow 的 load_default 不接受 size
        font = ImageFont.load_default()
    for i, (im, (_, t)) in enumerate(zip(imgs, frames)):
        if im.width != cw:
            im = im.resize((cw, int(im.height * cw / im.width)))
        d = ImageDraw.Draw(im)
        d.rectangle((0, 0, 96, 30), fill=(0, 0, 0))
        d.text((6, 2), f"{t:.1f}s", fill=(255, 255, 0), font=font)
        grid.paste(im, ((i % cols) * cw, (i // cols) * ch))
    grid.save(out_path, quality=88)
    return out_path


def check(refs, video, n_frames=6, interval=2.5, tag=None, repeat=1):
    """逐人比对；repeat>1 时多次采样并聚合（单次调用实测波动 0.6 分、swaps 0-1 跳变）。"""
    llm = Qwen4MaxClient()
    os.makedirs(OUT_DIR, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="identity_")
    frames = extract_frames(video, n_frames, interval, tmp)
    if not frames:
        print(f"❌ 抽帧失败：{video}")
        return None
    grid = build_grid(frames, os.path.join(tmp, "grid.jpg"))
    content = [{"type": "text", "text": QUESTION.format(
        n_refs=len(refs), n_frames=len(frames))}]
    for p in refs + [grid]:
        b64, mime = llm._encode_image(p)
        content.append({"type": "image_url",
                        "image_url": {"url": f"data:{mime};base64,{b64}"}})
    runs = []
    for _ in range(max(1, repeat)):
        try:
            d = llm._extract_json(
                llm.chat([{"role": "user", "content": content}],
                         temperature=0.2, max_tokens=2500))
        except ValueError:
            continue
        d["summary"] = summarize(d)
        runs.append(d)
    if not runs:
        print("❌ 评审输出全部无法解析为 JSON")
        return None
    data = dict(runs[-1])
    data["_meta"] = {"video": video, "refs": refs, "frames": len(frames),
                     "interval": interval, "repeat": len(runs)}
    data["summary"] = summarize_multi(runs) if len(runs) > 1 else runs[0]["summary"]
    if len(runs) > 1:
        data["_runs"] = runs
    name = tag or os.path.splitext(os.path.basename(video))[0]
    with open(os.path.join(OUT_DIR, f"{name}.json"), "w") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    return data


def summarize(data):
    """聚合指标：主判定看逐人分数与 swaps，extra/missing 只作信息项。

    VLM 自评的 overall 与逐人分数实测脱节（逐人出现 3 分仍给 overall 4），
    因此不采信，改由代码从逐人分数聚合。"""
    people = data.get("people") or []
    scores = [p["score"] for p in people if isinstance(p.get("score"), int)]
    types, drift = {}, 0
    for p in people:
        issues = p.get("issues") or []
        if issues:
            drift += 1
        for it in issues:
            t = it.get("type", "其它")
            types[t] = types.get(t, 0) + 1
    return {"n_people": len(people),
            "n_found": sum(1 for p in people if p.get("found")),
            "score_mean": round(sum(scores) / len(scores), 2) if scores else None,
            "score_min": min(scores) if scores else None,
            "n_swaps": len(data.get("swaps") or []),
            "n_drift_people": drift, "drift_types": types,
            "n_extra": len(data.get("extra") or []),      # 信息项
            "n_missing": len(data.get("missing") or [])}  # 信息项


def summarize_multi(runs):
    """多次采样的聚合：只聚整体指标，不做跨次逐人对齐。

    每次 VLM 生成的 ref 描述措辞不同，强行按描述或顺序对齐会把不同人配到一起；
    因此逐人明细保留在 _runs 里，聚合只看均值/最低分/互换出现率。"""
    per = [r["summary"] for r in runs]
    means = [p["score_mean"] for p in per if p["score_mean"] is not None]
    mins = [p["score_min"] for p in per if p["score_min"] is not None]
    swaps = [p["n_swaps"] for p in per]
    avg = lambda xs: round(sum(xs) / len(xs), 2) if xs else None
    return {"repeat": len(runs),
            "score_mean": avg(means),
            "score_mean_range": [min(means), max(means)] if means else None,
            "score_min": avg(mins),
            "swap_rate": round(sum(1 for s in swaps if s > 0) / len(swaps), 2),
            "n_swaps_mean": avg(swaps),
            "n_drift_people": avg([p["n_drift_people"] for p in per]),
            "n_extra": avg([p["n_extra"] for p in per]),
            "n_missing": avg([p["n_missing"] for p in per])}


def report(tag, data):
    s = data["summary"]
    rep = s.get("repeat", 1)
    print(f"\n===== {tag} =====")
    if rep > 1:
        print(f"  采样 {rep} 次：逐人均值 {s['score_mean']}（各次 {s['score_mean_range']}）"
              f" / 最低 {s['score_min']}"
              f" | 互换出现率 {s['swap_rate']}（均值 {s['n_swaps_mean']} 次）"
              f" | 漂移 {s['n_drift_people']} 人")
        print(f"  信息项：多人 {s['n_extra']} / 缺人 {s['n_missing']}（跨次均值）")
        print("  —— 以下为最后一次采样的逐人明细 ——")
    else:
        print(f"  逐人均值 {s['score_mean']} / 最低 {s['score_min']} "
              f"| 找到 {s['n_found']}/{s['n_people']} 人 "
              f"| 身份互换 {s['n_swaps']} 次 | 漂移 {s['n_drift_people']} 人 {s['drift_types']}")
        print(f"  （VLM 自评 overall={data.get('overall')}，仅参考）"
              f"  信息项：多人 {s['n_extra']} / 缺人 {s['n_missing']}")
    for p in data.get("people") or []:
        score = p.get("score")
        mark = "✅" if isinstance(score, int) and score >= 4 else (
            "⚠️" if isinstance(score, int) and score == 3 else "❌")
        print(f"  {mark} {p.get('ref')}：found={p.get('found')} score={score}")
        for it in p.get("issues") or []:
            print(f"       - [{it.get('type')}] {it.get('at')} {it.get('detail')}")
    if data.get("swaps"):
        print("  ⛔ 身份互换：")
        for s in data["swaps"]:
            print(f"       - {s.get('at')} {s.get('a')} ⇄ {s.get('b')}：{s.get('detail')}")
    if data.get("missing"):
        print("  ℹ️ 单帧缺人（信息项）：")
        for m in data["missing"]:
            who = m.get("who") if isinstance(m, dict) else m
            at = m.get("at", "") if isinstance(m, dict) else ""
            conf = m.get("confidence", "?") if isinstance(m, dict) else "?"
            print(f"       - {at} {who}  [{conf}]")
    if data.get("extra"):
        print("  ℹ️ 单帧多人（信息项）：")
        for e in data["extra"]:
            detail = e.get("detail") if isinstance(e, dict) else e
            at = e.get("at", "") if isinstance(e, dict) else ""
            conf = e.get("confidence", "?") if isinstance(e, dict) else "?"
            print(f"       - {at} {detail}  [{conf}]")


def main():
    ap = argparse.ArgumentParser(description="逐人身份一致性度量")
    ap.add_argument("--refs", nargs="+", required=True, help="参考图，顺序即图1..图N")
    ap.add_argument("--video", required=True)
    ap.add_argument("--frames", type=int, default=6)
    ap.add_argument("--interval", type=float, default=2.5, help="抽帧间隔秒")
    ap.add_argument("--tag", default=None, help="报告文件名")
    ap.add_argument("--repeat", type=int, default=1,
                    help="采样次数；单次调用波动约 0.6 分，对比实验建议 ≥3")
    args = ap.parse_args()
    if not config.check_credentials():
        return 1
    data = check(args.refs, args.video, args.frames, args.interval, args.tag,
                 args.repeat)
    if not data:
        return 1
    report(args.tag or os.path.basename(args.video), data)
    return 0


if __name__ == "__main__":
    sys.exit(main())
