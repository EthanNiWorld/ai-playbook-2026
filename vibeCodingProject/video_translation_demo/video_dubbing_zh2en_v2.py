"""
方案 B v2：百炼 DIY pipeline 改进版（中→英视频配音，保留原音色 + BGM 保真）

相对 video_dubbing_zh2en.py（v1）的四项改进：
1. 去 vocalremover 手动步骤：ffmpeg 自动抽视频原音轨直接 ASR；
   若本机已装 demucs，则自动分离人声/伴奏（人声供 ASR 与声音复刻）。
2. BGM 保真：英文人声与 demucs 分离出的原伴奏 amix 混音，不再整段丢弃背景音。
3. 上下文翻译：qwen-plus 一次性翻译全部句子（JSON 输出），口播化 + 词数约束，
   替代 v1 的逐句独立 qwen-mt-plus，术语/指代更一致、译文长度更贴合配音窗口。
4. 截断修复：英文超长时先让 LLM 压缩重译并重新合成，再温和 atempo；
   不再直接截断丢内容（极端情况下允许片尾定格保完整音频，并显式 warning）。

模型：ASR qwen-audio-3.1-asr-flash / 翻译 qwen-plus / 复刻 voice-enrollment /
     TTS qwen-audio-3.1-tts-plus（均与 v1 同代际，仅翻译换为通用模型做上下文翻译）

用法：
  .venv/bin/python video_dubbing_zh2en_v2.py <本地视频路径>
产物：output/compare/B_bailian_v2_en.mp4 + B_bailian_v2_stats.json
"""
import os
import sys
import json
import time
import logging
import subprocess
import tempfile
from pathlib import Path

from dotenv import load_dotenv

PROJECT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_DIR))
load_dotenv(PROJECT_DIR.parent.parent / ".env")  # 仓库根 .env，不覆盖已有环境变量

from openai import OpenAI
from video_dubbing_zh2en import VideoDubbingPipeline, get_audio_duration

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s", datefmt="%H:%M:%S")
logger = logging.getLogger("video_dubbing_v2")

OUT_DIR = PROJECT_DIR / "output" / "compare"
MT_CONTEXT_MODEL = os.getenv("DUB_MT_MODEL", "qwen4-max")  # 效果优先：旗舰 Qwen4-Max（可用 DUB_MT_MODEL 覆盖）
# qwen4 代起 max_tokens 限制思考+回答总量；翻译任务显式关闭思考，保证 JSON 输出稳定与速度
MT_EXTRA_BODY = {"enable_thinking": False} if MT_CONTEXT_MODEL.startswith("qwen4") else {}


def _run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, check=True, **kw)


def _parse_translations(data, n: int) -> dict:
    """把 LLM 返回的翻译 JSON 归一化为 {id: en}。

    兼容多种形态（qwen4-max 在单句时可能简化为字符串数组）：
      {"translations": [{"id":1,"en":"..."}]} / {"translations": ["..."]}
      [{"id":1,"en":"..."}] / ["..."] / {"translations": {"1": "..."}}
    """
    items = data
    if isinstance(data, dict):
        items = data.get("translations", data.get("results", data))
    if isinstance(items, dict):  # {"1": "..."} 形态
        return {int(k): str(v).strip() for k, v in items.items() if str(k).isdigit()}
    en_map = {}
    if isinstance(items, list):
        for i, t in enumerate(items):
            if isinstance(t, str):
                en_map[i + 1] = t.strip()
            elif isinstance(t, dict):
                tid = t.get("id", i + 1)
                en = t.get("en") or t.get("translation") or t.get("text") or ""
                en_map[int(tid)] = str(en).strip()
    if not en_map:
        raise ValueError(f"无法解析翻译 JSON: {str(data)[:200]}")
    return en_map


class VideoDubbingPipelineV2(VideoDubbingPipeline):
    """在 v1 Pipeline 上复用 ASR / 克隆 / TTS 合成，替换翻译与合成策略。"""

    # ---- Step 0: 自动抽原音轨（替代手动 vocalremover） ----
    @staticmethod
    def _extract_audio(video_path: str, work_dir: str) -> str:
        audio_path = os.path.join(work_dir, "source.wav")
        _run(["ffmpeg", "-i", video_path, "-vn", "-ar", "44100", "-ac", "2", "-y", audio_path])
        return audio_path

    # ---- Step 1: demucs 分离人声/伴奏（未安装或失败则降级，不阻塞主链路） ----
    def _separate(self, audio_path: str, work_dir: str):
        try:
            import demucs  # noqa: F401
        except ImportError:
            logger.info("demucs 未安装，跳过人声/伴奏分离（BGM 保真不可用）")
            return None, None
        sep_dir = os.path.join(work_dir, "sep")
        try:
            # 统一输入名，输出固定为 sep/htdemucs/source/{vocals,no_vocals}.wav
            src = os.path.join(work_dir, "source.wav")
            t0 = time.time()
            _run([
                sys.executable, "-m", "demucs", "--two-stems=vocals", "-n", "htdemucs",
                "-o", sep_dir, src,
            ], timeout=600)
            vocals = os.path.join(sep_dir, "htdemucs", "source", "vocals.wav")
            no_vocals = os.path.join(sep_dir, "htdemucs", "source", "no_vocals.wav")
            if os.path.exists(vocals) and os.path.exists(no_vocals):
                logger.info(f"demucs 分离完成（{time.time()-t0:.0f}s）")
                return vocals, no_vocals
            logger.warning("demucs 输出缺失，降级为不分离")
        except Exception as e:
            logger.warning(f"demucs 分离失败，降级为不分离: {str(e)[:200]}")
        return None, None

    # ---- Step 3: 上下文整段翻译（JSON mode，口播化 + 词数约束） ----
    def _translate_with_context(self, sentences):
        client = OpenAI(api_key=self.api_key, base_url=self.compat_url)
        items = [
            {
                "id": i + 1,
                "zh": s["text"],
                "duration_s": round((s["end_time"] - s["begin_time"]) / 1000, 1),
            }
            for i, s in enumerate(sentences)
        ]
        prompt = (
            "你是视频配音翻译专家。把下列中文字幕句翻译成英文配音稿，要求：\n"
            "1. 口语化、自然流畅，适合直接朗读配音；\n"
            "2. 结合全部句子的上下文，保持术语与指代一致；\n"
            "3. 控制长度：每句英文单词数 ≤ 对应中文字数 × 0.9"
            "（保证英文朗读时长不超过原中文句的配音窗口）；\n"
            "4. 保留原意与意境（古诗可意译，不必逐字）。\n"
            "5. 只用常规标点（逗号、句号），不要用破折号、省略号、冒号"
            "（特殊标点会让 TTS 产生过长停顿）。\n"
            f"输入句子 JSON：{json.dumps(items, ensure_ascii=False)}\n"
            '只输出 JSON：{"translations":[{"id":1,"en":"..."}]}'
        )
        resp = client.chat.completions.create(
            model=MT_CONTEXT_MODEL,
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
            temperature=0.3,
            extra_body=MT_EXTRA_BODY,
        )
        data = json.loads(resp.choices[0].message.content)
        en_map = _parse_translations(data, len(sentences))
        for i, s in enumerate(sentences):
            s["text_en"] = en_map.get(i + 1) or s["text"]
        logger.info(f"上下文翻译完成: {[s['text_en'] for s in sentences]}")
        return sentences

    # ---- 超长时压缩重译（保留句结构，约束总词数） ----
    def _compress_translation(self, sentences, target_total_words: int):
        client = OpenAI(api_key=self.api_key, base_url=self.compat_url)
        items = [{"id": i + 1, "en": s["text_en"]} for i, s in enumerate(sentences)]
        cur_words = sum(len(s["text_en"].split()) for s in sentences)
        prompt = (
            f"以下英文配音稿共 {cur_words} 词，朗读时长超过视频配音窗口。"
            f"请在保持原意与 {len(sentences)} 句结构不变的前提下压缩到总词数 ≤ {target_total_words} 词，"
            "保持口语化、自然；只用常规标点（逗号、句号），不要用破折号、省略号。\n"
            f"输入 JSON：{json.dumps(items, ensure_ascii=False)}\n"
            '只输出 JSON：{"translations":[{"id":1,"en":"..."}]}'
        )
        resp = client.chat.completions.create(
            model=MT_CONTEXT_MODEL,
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
            temperature=0.3,
            extra_body=MT_EXTRA_BODY,
        )
        data = json.loads(resp.choices[0].message.content)
        en_map = _parse_translations(data, len(sentences))
        for i, s in enumerate(sentences):
            s["text_en"] = en_map.get(i + 1) or s["text_en"]
        logger.info(f"压缩重译完成（{cur_words} → 目标≤{target_total_words} 词）: "
                    f"{[s['text_en'] for s in sentences]}")
        return sentences

    # ---- Step 7: 合成最终视频（新时长策略 + BGM 混音） ----
    def _compose_v2(self, video_path, sentences, accompaniment, work_dir, output_path):
        full = next(s for s in sentences if s.get("en_is_full_track"))
        en_audio = full["en_audio_path"]
        video_dur = get_audio_duration(video_path)
        en_dur = get_audio_duration(en_audio)
        ratio = en_dur / max(video_dur, 0.01)
        stats = {"video_duration_s": round(video_dur, 2), "en_duration_s": round(en_dur, 2)}

        # atempo：>1.0 即温和加速对齐视频时长；封顶 1.6，超过则保内容、片尾定格
        tempo = min(ratio, 1.6) if ratio > 1.0 else 1.0
        stats["atempo"] = round(tempo, 3)
        stats["content_truncated"] = False
        if tempo > 1.0:
            adapted = os.path.join(work_dir, "en_adapted.wav")
            _run(["ffmpeg", "-i", en_audio, "-filter:a", f"atempo={tempo:.4f}", "-y", adapted])
            en_audio = adapted
            en_dur = get_audio_duration(en_audio)
        if ratio > 1.6:
            logger.warning(f"英文 {ratio:.2f}x 超长，atempo 封顶 1.6；片尾定格保留完整音频（不截断内容）")
        stats["en_final_duration_s"] = round(en_dur, 2)
        mix_dur = max(video_dur, en_dur) + 0.1

        if accompaniment:
            # 英文人声 + 原伴奏混音（BGM 保真）；人声 apad 对齐、伴奏音量 0.85
            fc = (
                f"[1:a]apad=whole_dur={mix_dur:.2f}[voice];"
                f"[2:a]volume=0.85,atrim=0:{mix_dur:.2f}[bgm];"
                f"[voice][bgm]amix=inputs=2:duration=longest:normalize=0,"
                f"atrim=0:{mix_dur:.2f}[aout]"
            )
            cmd = [
                "ffmpeg", "-i", video_path, "-i", en_audio, "-i", accompaniment,
                "-filter_complex", fc,
                "-map", "0:v:0", "-map", "[aout]",
                "-c:v", "copy", "-c:a", "aac", "-y", output_path,
            ]
            stats["bgm_preserved"] = True
        else:
            cmd = [
                "ffmpeg", "-i", video_path, "-i", en_audio,
                "-map", "0:v:0", "-map", "1:a:0",
                "-c:v", "copy", "-c:a", "aac", "-y", output_path,
            ]
            stats["bgm_preserved"] = False
        if en_dur <= video_dur + 0.05:
            cmd.insert(-2, "-shortest")
        _run(cmd)
        return stats

    def run_v2(self, video_path: str):
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        work_dir = tempfile.mkdtemp(prefix="dubbing_v2_")
        timings = {}
        t_all = time.time()

        def _step(name, fn, *args):
            t0 = time.time()
            out = fn(*args)
            timings[name] = round(time.time() - t0, 1)
            logger.info(f"[{name}] 完成，耗时 {timings[name]}s")
            return out

        audio_path = _step("extract_audio", self._extract_audio, video_path, work_dir)
        vocals, accompaniment = _step("separate", self._separate, audio_path, work_dir)
        asr_input = vocals or audio_path
        sentences = _step("asr", self._run_asr, asr_input)
        sentences = _step("translate", self._translate_with_context, sentences)

        clone_input = vocals or audio_path
        voice_id = _step("clone", self._clone_voice, clone_input)
        sentences = _step("tts", self._synthesize, sentences, voice_id, work_dir)

        # 超长 → 压缩重译 → 重新合成（仅一次）
        video_dur = get_audio_duration(video_path)
        full = next((s for s in sentences if s.get("en_is_full_track")), None)
        if not full or not full.get("en_audio_path"):
            raise RuntimeError("TTS 未产出整段音频")
        ratio = full["en_full_duration_s"] / max(video_dur, 0.01)
        retranslated = False
        if ratio > 1.15:
            cur_words = sum(len(s["text_en"].split()) for s in sentences)
            target_words = max(4, int(cur_words * 1.02 / ratio))
            logger.info(f"英文 {ratio:.2f}x 超长，触发压缩重译（目标 {target_words} 词）")
            sentences = _step("compress_translate", self._compress_translation, sentences, target_words)
            sentences = _step("tts_retry", self._synthesize, sentences, voice_id, work_dir)
            retranslated = True

        output_path = str(OUT_DIR / f"B_bailian_v2_{MT_CONTEXT_MODEL}_en.mp4")
        compose_stats = _step("compose", self._compose_v2, video_path, sentences, accompaniment, work_dir, output_path)

        stats = {
            "pipeline": "B_bailian_v2",
            "models": {"asr": self.asr_model, "mt": MT_CONTEXT_MODEL, "tts": self.tts_model},
            "timings_s": timings,
            "wall_elapsed_s": round(time.time() - t_all, 1),
            "sentences": [
                {"zh": s["text"], "en": s["text_en"],
                 "begin_s": s["begin_time"] / 1000, "end_s": s["end_time"] / 1000}
                for s in sentences
            ],
            "compress_retranslated": retranslated,
            **compose_stats,
            "output": os.path.relpath(output_path, PROJECT_DIR),
        }
        (OUT_DIR / f"B_bailian_v2_{MT_CONTEXT_MODEL}_stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2))
        logger.info(f"输出: {output_path}\n统计: {json.dumps(stats, ensure_ascii=False)}")
        return output_path, stats


def main():
    video_path = sys.argv[1]
    region = os.getenv("DUB_REGION", "intl")
    key_env, url_env = {
        "intl": ("DASHSCOPE_API_KEY_INTL_SG_TEST", "DASHSCOPE_API_KEY_INTL_SG_TEST_URL"),
        "cn": ("DASHSCOPE_API_KEY_INTL_BJ_TEST", "DASHSCOPE_API_KEY_INTL_BJ_TEST_URL"),
    }[region]
    os.environ[url_env] = os.getenv(url_env, "")  # 确保父类端点推导读到配对变量
    pipeline = VideoDubbingPipelineV2(api_key=os.environ[key_env], region=region)
    pipeline.run_v2(video_path)


if __name__ == "__main__":
    main()
