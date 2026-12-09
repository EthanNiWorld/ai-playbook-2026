"""成片质量评审 — 代码硬指标 + VLM 语义评审（qwen4-max 吃视频 + 参考图）

分层原则（沿用 presale eval-based-loop 的「按出错成本分层」）：
  代码层负责确定性的东西 —— 规格（画幅/像素档位/fps/时长）、音轨（缺失/全静音）、
  黑场、静帧、台词 ASR 回验。
  VLM 只负责它擅长的语义层 —— 人物一致性、真实度（不像 AI）、流畅性、叙事符合度、
  台词与口型。
  绝不让 judge 用自身记忆判事实（不评「这是谁」「这地方真实存在吗」）。
  也绝不让未标定的度量当硬门：2026-12-09 标定 qwen3-vl-embedding，参考图 vs 成片抽帧
  的余弦相似度「同一人」均值 0.232、「不同人」0.213、「无人场景」0.257，三组重叠
  （间隔 -0.2465），向量被场景语义主导而非人物身份 → 只能作信息项，不进硬门。
  标定脚本：scripts/probe_identity_calib.py。

运行（单条自检，需真实素材与 Key）：
  .venv/bin/python eval-based-loop/judge_video.py <run目录> [场景号]
"""
import base64
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT))
sys.path.insert(0, str(PROJECT / "scripts"))

import config  # noqa: E402
from llm_client import Qwen4MaxClient  # noqa: E402
from qa_dubbing import asr as asr_text, similarity  # noqa: E402

# 评审模型可配置；默认 qwen4-max（已实测支持 video_url / 多图 / 视频+图混合输入）
JUDGE_MODEL = os.getenv("JUDGE_MODEL", "qwen4-max")
# 只评测该视频模型产出的成片（用户口径：只测 happywan-prime 产生的）
TARGET_VIDEO_MODEL = os.getenv("SDP_EVAL_VIDEO_MODEL", "happywan-prime")
CACHE_DIR = Path(os.getenv("SDP_EVAL_CACHE", "/tmp/sdp_eval"))

# HappyWan 的 480P/720P/1080P 是像素预算档位，实际宽高随 ratio 变化（实测 720P 3:4
# → 834×1112）。未知组合只作信息项，不判失败，避免把未验证的档位当硬门。
PIXEL_BUDGET = {
    ("480P", "3:4"): 560 * 752, ("480P", "16:9"): 854 * 480, ("480P", "9:16"): 480 * 854,
    ("720P", "3:4"): 834 * 1112, ("720P", "16:9"): 1280 * 720, ("720P", "9:16"): 720 * 1280,
    ("1080P", "3:4"): 1248 * 1664, ("1080P", "16:9"): 1920 * 1080,
    ("1080P", "9:16"): 1080 * 1920,
}
EXPECTED_FPS = 24.0
ASPECT_TOL = 0.03          # 画幅偏差容忍（相对）
PIXEL_TOL = 0.08           # 像素预算偏差容忍（相对）
DURATION_SHORT_TOL = 1.5   # 与 pipeline._check_clip_duration 同口径
DURATION_MIN = 2.0         # 低于此值属平台短时长故障
SILENCE_DB = -55.0         # 与 qa_continuity 同口径
BLACK_MIN = 0.5            # 黑场累计超过此值判失败
FREEZE_MIN = 2.0           # 静帧累计达到此值判提醒
DIALOGUE_PASS = 0.85       # 与 pipeline / qa_dubbing 同口径
DIALOGUE_FAIL = 0.60       # 低于此值属严重漏读/幻觉，判失败
MAX_VIDEO_BYTES = 6 * 1024 * 1024   # 降采样后体积上限（base64 后约 8MB）

DIMENSIONS = ("identity", "realism", "fluency", "narrative", "dialogue")
_VERDICTS = ("pass", "warn", "fail")
# 判据版本：RUBRIC 的输出 schema 或判定规则一改就递增。基线跨版本不可比，
# eval_harness._compare 靠它拦截「拿旧口径基线给新口径打分」的静默对比。
RUBRIC_VERSION = "3"

RUBRIC = """你是短剧成片质量评审员。评审对象是视频生成模型一次生成的整场成片。

【重要边界】
1. 只根据你实际看到的视频画面与参考图判断。不要用你自己的记忆或常识去判断事实
   （不要评「这是谁」「这地方真实存在吗」「品牌是否真实」）。
2. 参考图只用于人物一致性对照；不要因为参考图的背景/构图/光线与成片不同就扣分。
3. 看不清、镜头没拍到、无法判断的维度给 null，并在 issues 里说明，不要猜。
4. 不要复述 prompt，只报问题。

评分维度（各 1-5 分，5 为最好；无法判断给 null）：
- identity 人物一致性：成片人物与参考图是否同一人 —— 脸型五官、发型发色、服饰、
  年龄段全程稳定；有无变脸、五官漂移、多人混淆、服饰中途突变。
- realism 真实度（不像 AI）：皮肤与毛发质感、手指/牙齿/眼睛等细节、光影与物理
  合理性、物体形变与穿帮；是否一眼看出是 AI 生成（塑料感、涂抹感、过度锐化）。
- fluency 流畅性：动作是否连贯自然，有无卡顿/跳帧/闪烁/肢体畸变/物体凭空出现或
  消失；镜头运动与切镜是否顺。
- narrative 叙事符合度：是否演出了场景描述要求的场景、动作、道具与镜头设计。
- dialogue 口型同步（仅凭画面）：说话时口型开合是否与台词节奏匹配、有无口型僵住不动/
  与说话人不对应/明显提前滞后；台词内容是否说对由代码层 ASR 判定（见 system_meta
  的 dialogue_sim），你可能听不到音轨，不要因为听不到声音就给 null。

输出严格 JSON（不要 markdown 代码块、不要任何额外文字）：
{"scores":{"identity":n,"realism":n,"fluency":n,"narrative":n,"dialogue":n},
 "verdict":"pass|warn|fail",
 "checks":[{"item":"清单原文","kind":"contain|avoid","result":"yes|no|na","at":"00:07"}],
 "issues":[{"text":"具体问题，尽量带时间点，如 00:07 手指畸变","severity":"minor|major"}],
 "one_line":"一句话结论"}

逐项核对（checks）：<must_contain> 与 <must_avoid> 里的每一条都要输出一条 checks 记录，
item 照抄该条清单原文（不要改写、不要合并成一条、不要漏项），kind 填 contain 或 avoid。
- must_contain：result=yes 表示画面里确实出现了该内容；no 表示没有；na 表示镜头没拍到或无法判断。
- must_avoid：result=yes 表示**确实发生了**该问题（命中）；no 表示没有发生；na 表示无法判断。
- at 填你得出该结论的时间点（命中 must_avoid 时必填），无法定位填 ""。
两个清单都为空时 checks 给空数组。checks 与 issues 分工：checks 只回答清单条目，
issues 用来报清单之外你自己发现的问题。

issues 严重度（severity）：
- major：影响交付 —— 变脸/五官漂移、多人混淆、手指或肢体畸变、物体融化、乱码文字、
  口型明显不同步、必需内容缺失。
- minor：不影响交付的轻微瑕疵 —— 降采样导致的偏软、背景细节模糊、参考图未提供的
  装饰差异、边缘人物轻微漂移。
判据：只要存在任一 severity=major 的 issue，verdict 不得给 pass。
纯 minor 可以给 pass，但必须把 minor 列出来。
降采样造成的模糊一律归 minor（不要因为降采样扣 realism 或报 major）。

判 fail：变脸或多人混淆、明显 AI 穿帮（手指畸变/物体融化/乱码文字）、严重卡顿或
形变、台词完全没说或口型完全对不上。
判 warn：轻微瑕疵但仍可交付。"""


# ---------- 可调开关 ----------

def judge_concurrency() -> int:
    """评审并发数，默认 3（视频请求体大，并发高易触发写超时）。"""
    raw = os.getenv("EVAL_JUDGE_CONCURRENCY") or "3"
    try:
        value = int(raw)
    except ValueError:
        raise ValueError("EVAL_JUDGE_CONCURRENCY 必须是正整数") from None
    if value < 1:
        raise ValueError("EVAL_JUDGE_CONCURRENCY 必须是正整数")
    return value


def judge_thinking() -> bool:
    """评审是否开思考，默认关（qwen4 代思考默认开启且吃 max_tokens 额度）。

    关闭时靠 RUBRIC 的分维要求约束输出；需要长思考做终审时置 EVAL_JUDGE_THINKING=1。
    """
    return (os.getenv("EVAL_JUDGE_THINKING") or "0").strip().lower() in ("1", "true", "yes")


def judge_thinking_name() -> str:
    return "on" if judge_thinking() else "off"


def judge_max_tokens() -> int:
    return 8000 if judge_thinking() else 3000


# ---------- 与 pipeline 同口径的纯函数（单测里断言一致性，防漂移） ----------

def oneshot_lines(sc: dict) -> list:
    """整场一镜的台词真值：scene_prompt 里引号包住的全部台词 + dialogue 字段。

    与 ShortDramaPipeline._scene_oneshot_lines 同口径：one-shot 下模型按 scene_prompt
    生成语音，台词往往不止 dialogue 一句（2026-12-09 实测只拿 dialogue 回验得 72% 假低分）。
    """
    base = (sc.get("scene_prompt") or "").strip()
    found = re.findall(r"“([^”]{2,})”", base) + re.findall(r'"([^"]{2,})"', base)
    line = (sc.get("dialogue") or "").strip()
    if line:
        found.append(line)
    out, seen = [], set()
    for l in found:
        l = l.strip()
        if l and l not in seen:
            seen.add(l)
            out.append(l)
    return out


def norm_for_asr(text: str) -> str:
    """ASR 比对前去掉标点与空白（与 pipeline._norm_for_asr 同口径）。

    ASR 标点与原文常不一致，未归一化时 84.8% 卡在 85% 阈值下（2026-12-09 实测）。
    """
    return re.sub(r"[，。！？、；：,.!?;:—\-…\"“”‘’'（）()《》\s]", "", text or "")


def oneshot_duration(sc: dict) -> int:
    """整场时长：scene_duration 优先，否则 shots 求和；clamp 到 [8, 45]。

    与 ShortDramaPipeline._scene_oneshot_duration 同口径（平台 <8s 档位会输出 2s 短片）。
    """
    dur = sc.get("scene_duration")
    if not isinstance(dur, int) or dur <= 0:
        dur = sum(s.get("duration") or 0 for s in (sc.get("shots") or [])
                  if isinstance(s.get("duration"), int))
    if not dur or dur <= 0:
        dur = 10
    return max(8, min(config.ONESHOT_MAX_DURATION, int(dur)))


# ---------- 本地确定性探测 ----------

def probe_spec(path: str) -> dict:
    """ffprobe 规格：分辨率 / fps / 编码 / 时长 / 是否含音轨。"""
    out = {"has_video": False, "has_audio": False, "width": 0, "height": 0,
           "fps": 0.0, "vcodec": "", "duration": 0.0}
    try:
        r = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries",
             "format=duration:stream=codec_type,codec_name,width,height,r_frame_rate",
             "-of", "json", path], capture_output=True, text=True, timeout=60)
        data = json.loads(r.stdout or "{}")
    except (subprocess.SubprocessError, OSError, json.JSONDecodeError) as e:
        out["probe_error"] = f"{type(e).__name__}: {str(e)[:120]}"
        return out
    out["duration"] = float((data.get("format") or {}).get("duration") or 0)
    for st in data.get("streams") or []:
        if st.get("codec_type") == "video" and not out["has_video"]:
            out["has_video"] = True
            out["width"] = int(st.get("width") or 0)
            out["height"] = int(st.get("height") or 0)
            out["vcodec"] = st.get("codec_name") or ""
            num, _, den = (st.get("r_frame_rate") or "0/1").partition("/")
            try:
                out["fps"] = round(float(num) / float(den or 1), 3)
            except (ValueError, ZeroDivisionError):
                out["fps"] = 0.0
        elif st.get("codec_type") == "audio":
            out["has_audio"] = True
    return out


_BLACK_RE = re.compile(r"black_duration:([\d.]+)")
_FREEZE_RE = re.compile(r"freeze_duration: ([\d.]+)")
_MEAN_RE = re.compile(r"mean_volume: (-?[\d.]+) dB")
_MAX_RE = re.compile(r"max_volume: (-?[\d.]+) dB")


def scan_stream(path: str) -> dict:
    """单遍 ffmpeg 同时取：音量（volumedetect）、黑场（blackdetect）、静帧（freezedetect）。"""
    out = {"mean_volume_db": None, "max_volume_db": None,
           "black_seconds": 0.0, "freeze_seconds": 0.0}
    try:
        r = subprocess.run(
            ["ffmpeg", "-hide_banner", "-nostats", "-i", path,
             "-vf", f"blackdetect=d={BLACK_MIN}:pix_th=0.10,freezedetect=n=0.001:d={FREEZE_MIN}",
             "-af", "volumedetect", "-f", "null", "-"],
            capture_output=True, text=True, timeout=300)
    except (subprocess.SubprocessError, OSError) as e:
        out["scan_error"] = f"{type(e).__name__}: {str(e)[:120]}"
        return out
    err = r.stderr or ""
    out["black_seconds"] = round(sum(float(x) for x in _BLACK_RE.findall(err)), 3)
    out["freeze_seconds"] = round(sum(float(x) for x in _FREEZE_RE.findall(err)), 3)
    m, x = _MEAN_RE.search(err), _MAX_RE.search(err)
    if m:
        out["mean_volume_db"] = float(m.group(1))
    if x:
        out["max_volume_db"] = float(x.group(1))
    return out


def _extract_audio(video: str, tag: str) -> str | None:
    """抽 16k 单声道音轨（ASR 接口按扩展名判容器，直接传 mp4 会被当 mp3）。"""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    dst = CACHE_DIR / f"{tag}-audio.mp3"
    try:
        subprocess.run(["ffmpeg", "-y", "-i", video, "-vn", "-ac", "1", "-ar", "16000",
                        str(dst)], capture_output=True, timeout=180)
    except (subprocess.SubprocessError, OSError):
        return None
    return str(dst) if dst.is_file() and dst.stat().st_size > 0 else None


def hard_checks(case: dict, video_path: str, with_asr: bool = True) -> dict:
    """代码层确定性指标，不依赖任何模型判断。

    hard_fail：足以判失败的硬门（规格/音轨/黑场/台词严重不符）。
    warn：已知瑕疵（像素档位偏差、静帧、时长偏短、台词偏弱、ASR 不可用）——
         最终判定最多 warn，不给 pass（代码层已知有问题就不能算通过）。
    """
    h = {"video": os.path.basename(video_path), "hard_fail": [], "warn": []}
    if not os.path.isfile(video_path):
        h["hard_fail"].append("missing_video")
        return h
    spec = probe_spec(video_path)
    h.update(spec)
    if not spec["has_video"]:
        h["hard_fail"].append("no_video_stream")
        return h

    ratio = case.get("ratio") or config.ONESHOT_RATIO
    try:
        a, b = (ratio or "3:4").split(":")
        target = float(a) / float(b)
    except (ValueError, ZeroDivisionError):
        target = 0.75
    actual_ratio = spec["width"] / spec["height"] if spec["height"] else 0.0
    h["aspect_target"] = ratio
    h["aspect_ok"] = bool(actual_ratio and abs(actual_ratio - target) / target <= ASPECT_TOL)
    if not h["aspect_ok"]:
        h["hard_fail"].append("aspect_mismatch")

    budget = PIXEL_BUDGET.get((case.get("resolution") or "", ratio))
    if budget is None:
        h["pixel_budget"] = "unknown"
    else:
        h["pixel_budget"] = budget
        h["pixel_ok"] = bool(spec["width"] * spec["height"]
                             and abs(spec["width"] * spec["height"] - budget) / budget <= PIXEL_TOL)
        if not h["pixel_ok"]:
            h["warn"].append("pixel_budget_off")

    h["fps_ok"] = bool(spec["fps"] and abs(spec["fps"] - EXPECTED_FPS) <= 0.5)
    if not h["fps_ok"]:
        h["hard_fail"].append("fps_off")

    want = case.get("expected_duration") or 0
    h["expected_duration"] = want
    if spec["duration"] < DURATION_MIN or spec["duration"] > config.ONESHOT_MAX_DURATION + 2:
        h["hard_fail"].append("duration_out_of_range")
    elif want and spec["duration"] < want - DURATION_SHORT_TOL:
        h["warn"].append("duration_short")

    audio_expected = case.get("audio_expected", True)
    scan = scan_stream(video_path)
    h.update(scan)
    if audio_expected and not spec["has_audio"]:
        h["hard_fail"].append("no_audio")
    elif spec["has_audio"]:
        mean = scan.get("mean_volume_db")
        if mean is None:
            h["warn"].append("volume_unknown")
        elif mean < SILENCE_DB:
            h["hard_fail"].append("silent_audio")
    if scan.get("black_seconds", 0) > BLACK_MIN:
        h["hard_fail"].append("black_frames")
    if scan.get("freeze_seconds", 0) >= FREEZE_MIN:
        h["warn"].append("freeze_frames")

    expected = (case.get("dialogue_expected") or "").strip()
    if expected and audio_expected and with_asr:
        tag = re.sub(r"[^0-9A-Za-z_]+", "_", case.get("case_id") or "case")
        track = _extract_audio(video_path, tag)
        if not track:
            h["warn"].append("asr_failed")
        else:
            try:
                heard = asr_text(track)
            except Exception as e:  # ASR 不可用不是成片问题，只作提醒
                heard = f"<ASR异常 {type(e).__name__}>"
            if not heard or heard.startswith("<ASR"):
                h["warn"].append("asr_failed")
                h["dialogue_heard"] = (heard or "")[:200]
            else:
                sim = similarity(norm_for_asr(heard), norm_for_asr(expected))
                h["dialogue_sim"] = round(sim, 4)
                h["dialogue_heard"] = heard[:300]
                if sim < DIALOGUE_FAIL:
                    h["hard_fail"].append("dialogue_missing")
                elif sim < DIALOGUE_PASS:
                    h["warn"].append("dialogue_weak")
    h["dialogue_expected"] = expected[:300]

    # 镜头数：仅在评测集给了 expected_shots 时探测，且只作信息项（阈值未标定）。
    # 按需探测是为了让离线单测（夹具无 expected_shots）不触发真实 ffmpeg。
    want_shots = case.get("expected_shots")
    if isinstance(want_shots, int) and not isinstance(want_shots, bool) and want_shots > 0:
        h["shots_expected"] = want_shots
        h["shots_detected"] = count_shots(video_path)
        h["shots_ok"] = (None if h["shots_detected"] is None
                         else h["shots_detected"] == want_shots)
    return h


# ---------- VLM 评审 ----------

def resolve(path: str) -> str:
    """case 里的素材路径相对 config.OUTPUT_DIR（评测集不落本地绝对路径）。

    2026-12-09 首跑实踩：judge 直接对相对路径做 isfile 判空，参考图静默没传进去，
    identity 维度被打成 null —— 「无参考图」与「有参考图但没传」必须区分开。
    """
    return path if os.path.isabs(path) else os.path.join(config.OUTPUT_DIR, path)


def prepare_video(video: str, tag: str) -> str:
    """降采样到可内联 base64 的小片（480 宽 / 8fps / crf30），按 mtime+size 缓存。

    实测 21s 720P 原片 20.5MB → 1.17MB；超过 MAX_VIDEO_BYTES 时再降一档。
    """
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    st = os.stat(video)
    key = hashlib.md5(f"{video}|{st.st_size}|{int(st.st_mtime)}".encode()).hexdigest()[:12]
    dst = CACHE_DIR / f"{tag}-{key}.mp4"
    if dst.is_file() and dst.stat().st_size > 0:
        return str(dst)
    base = ["ffmpeg", "-y", "-i", video, "-c:v", "libx264", "-preset", "fast",
            "-c:a", "aac", "-b:a", "64k"]
    for vf in ("scale=480:-2,fps=8", "scale=384:-2,fps=5"):
        subprocess.run(base[:2] + ["-i", video, "-vf", vf] + base[4:]
                       + ["-crf", "30", str(dst)], capture_output=True, timeout=600)
        if dst.is_file() and 0 < dst.stat().st_size <= MAX_VIDEO_BYTES:
            return str(dst)
    return str(dst)


def extract_json(text: str) -> dict:
    """从模型输出里取 JSON 对象（容忍代码块包裹与前后缀文字）。"""
    if not text:
        return {}
    t = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.MULTILINE).strip()
    start, end = t.find("{"), t.rfind("}")
    if start < 0 or end <= start:
        return {}
    try:
        obj = json.loads(t[start:end + 1])
    except json.JSONDecodeError:
        return {}
    return obj if isinstance(obj, dict) else {}


def judge_valid(jd: dict) -> bool:
    """评审结果可用：verdict 是三档之一，且 scores 是非空字典。

    raw_ok 缺失时 verdict_of 会把 case 判 warn —— 「评审没给出可用结果」必须能与
    「评审判 warn」区分开，否则解析失败会伪装成通过率下降（presale 2026-11-12 曾 pass=0）。
    """
    return (jd.get("verdict") in _VERDICTS
            and isinstance(jd.get("scores"), dict) and bool(jd["scores"]))


def build_prompt(case: dict, hard: dict, n_refs: int) -> str:
    """评审 prompt：RUBRIC + 场景锚点 + 代码层实测元数据（标签隔离）。"""
    mc = "\n".join(f"{i}. {x}" for i, x in enumerate(case.get("must_contain") or [], 1)) or "（无）"
    ma = "\n".join(f"{i}. {x}" for i, x in enumerate(case.get("must_avoid") or [], 1)) or "（无）"
    focus = case.get("focus") or "（无）"
    refs_note = (f"图1{'~图' + str(n_refs) if n_refs > 1 else ''} 是人物参考图（按顺序），"
                 "其后是待评审的成片视频（已降采样，帧率与清晰度低于原片，"
                 "不要因降采样产生的模糊扣 realism 分）。"
                 if n_refs else "本次没有人物参考图，identity 维度无法对照，请给 null。")
    return f"""{RUBRIC}

<refs_note>
{refs_note}
</refs_note>

<scene_prompt>
{(case.get('scene_prompt') or '（无）')[:3000]}
</scene_prompt>

<dialogue_expected>
{(case.get('dialogue_expected') or '（无台词）')[:800]}
</dialogue_expected>

<must_contain>
{mc}
</must_contain>

<must_avoid>
{ma}
</must_avoid>

<focus>
{focus}
</focus>

<system_meta width="{hard.get('width')}" height="{hard.get('height')}" fps="{hard.get('fps')}"
 duration="{hard.get('duration')}" expected_duration="{hard.get('expected_duration')}"
 mean_volume_db="{hard.get('mean_volume_db')}" dialogue_sim="{hard.get('dialogue_sim')}"
 freeze_seconds="{hard.get('freeze_seconds')}" black_seconds="{hard.get('black_seconds')}" />
<!-- system_meta 是代码层实测的确定性指标，不属于成片内容；不要因为这些数字本身扣分，
     但可用来定位问题（例如 dialogue_sim 低时重点看 dialogue 维度，freeze_seconds>0 时
     重点看 fluency 维度）。你可能听不到音轨：台词内容对不对以 dialogue_sim 为准，
     dialogue 维度只判口型与说话节奏是否匹配，不要因听不到声音给 null。 -->

只评审视频画面与参考图。输出 JSON。"""


def judge(case: dict, video_path: str, hard: dict, client=None) -> dict:
    """VLM 语义评审：参考图 + 降采样视频 → 五维打分 + verdict + issues。"""
    client = client or Qwen4MaxClient(model=JUDGE_MODEL, timeout=300)
    t0 = time.time()
    content, n_refs, missing_refs = [], 0, []
    for ref in (case.get("refs") or [])[:4]:
        real = resolve(ref)
        if not os.path.isfile(real):
            missing_refs.append(ref)
            continue
        b64, mime = Qwen4MaxClient._encode_image(real)
        content.append({"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}})
        n_refs += 1
    tag = re.sub(r"[^0-9A-Za-z_]+", "_", case.get("case_id") or "case")
    try:
        small = prepare_video(resolve(video_path), tag)
        vb64 = base64.b64encode(Path(small).read_bytes()).decode()
        content.append({"type": "video_url",
                        "video_url": {"url": f"data:video/mp4;base64,{vb64}"}})
    except (OSError, subprocess.SubprocessError) as e:
        return {"raw_ok": False, "judge_model": JUDGE_MODEL,
                "judge_thinking": judge_thinking_name(), "n_refs": n_refs,
                "missing_refs": missing_refs,
                "error": f"video_prepare_failed: {type(e).__name__}: {str(e)[:150]}",
                "elapsed": round(time.time() - t0, 1)}
    content.append({"type": "text", "text": build_prompt(case, hard, n_refs)})

    out, err = {}, ""
    for attempt in range(2):
        try:
            text = client.chat([{"role": "user", "content": content}], temperature=0,
                               max_tokens=judge_max_tokens(), enable_thinking=judge_thinking())
            out = extract_json(text)
            if out:
                break
            err = "json_parse_failed"
        except Exception as e:  # 瞬态失败退避重试；最终失败靠 raw_ok=False 落到 warn
            err = f"{type(e).__name__}: {str(e)[:200]}"
            out = {}
        time.sleep(2 + attempt * 3)
    return {**out, "raw_ok": judge_valid(out), "judge_model": JUDGE_MODEL,
            "judge_thinking": judge_thinking_name(), "error": err,
            "n_refs": n_refs, "missing_refs": missing_refs,
            "elapsed": round(time.time() - t0, 1)}


_SHOT_PTS_RE = re.compile(r"pts_time:([\d.]+)")


def count_shots(path: str, threshold: float = 0.3) -> int | None:
    """scene detection 数镜头数（切点数 + 1）。探测失败返回 None，不猜。

    先作信息项：阈值与「模型用硬切还是渐变转场」强相关，one-shot 多镜头 prompt 下
    镜头边界不一定是硬切（2026-12-09 探测 v1-v5 的切点分布未标定），
    标定出稳定阈值前不进硬门。
    """
    try:
        r = subprocess.run(
            ["ffmpeg", "-hide_banner", "-nostats", "-i", path,
             "-vf", f"select='gt(scene,{threshold})',showinfo", "-an", "-f", "null", "-"],
            capture_output=True, text=True, timeout=300)
    except (subprocess.SubprocessError, OSError):
        return None
    if r.returncode != 0:
        return None
    return len(_SHOT_PTS_RE.findall(r.stderr or "")) + 1


def avoid_hit_policy() -> str:
    """must_avoid 命中时的判定档位：默认 warn；EVAL_AVOID_HIT=fail 升为硬失败。

    默认不直接判 fail：清单由 LLM 提炼，条目质量本身未校验，
    一条措辞含糊的条目不该一票否决成片。标定过清单质量后再升档。
    """
    return (os.getenv("EVAL_AVOID_HIT") or "warn").strip().lower()


def normalize_checks(jd: dict, case: dict) -> dict:
    """把评审返回的 checks 规整成可统计结构；缺字段/枚举外一律丢弃，不猜。

    「评审没答」与「评审答了否」必须分开：清单存在但 checks 缺失或条数对不上时，
    answered < expected，此时不能把该 case 当作清单核对通过。
    """
    want_c = [str(x) for x in (case.get("must_contain") or [])]
    want_a = [str(x) for x in (case.get("must_avoid") or [])]
    out = {"contain_yes": [], "contain_no": [], "avoid_hit": [], "avoid_miss": [],
           "na": [], "unknown": [], "answered": 0,
           "expected": len(want_c) + len(want_a)}
    raw = jd.get("checks")
    if not isinstance(raw, list):
        return out
    for c in raw:
        if not isinstance(c, dict):
            out["unknown"].append(str(c)[:80])
            continue
        kind, item, res = c.get("kind"), str(c.get("item") or "").strip(), c.get("result")
        if kind not in ("contain", "avoid") or res not in ("yes", "no", "na") or not item:
            out["unknown"].append(str(c)[:80])
            continue
        out["answered"] += 1
        rec = {"item": item[:60], "kind": kind, "at": str(c.get("at") or "")[:12]}
        if res == "na":
            out["na"].append(rec)
        elif kind == "contain":
            (out["contain_yes"] if res == "yes" else out["contain_no"]).append(rec)
        else:
            (out["avoid_hit"] if res == "yes" else out["avoid_miss"]).append(rec)
    return out


def normalize_issues(jd: dict) -> dict:
    """issues 规整成三档：major / minor / unknown（严重度无法判定）。

    旧 schema 的 issues 是纯字符串数组，没有严重度 → 归 unknown 且不参与压档，
    否则 _verdict_recorded 按现行规则重算旧记录时会把它们全压成 warn。
    """
    out = {"major": [], "minor": [], "unknown": []}
    raw = jd.get("issues")
    if not isinstance(raw, list):
        return out
    for it in raw:
        if isinstance(it, dict):
            text = str(it.get("text") or it.get("issue") or "").strip()
            sev = str(it.get("severity") or "").strip().lower()
            if text and sev in ("major", "minor"):
                out[sev].append({"text": text[:200], "severity": sev})
                continue
        out["unknown"].append({"text": str(it)[:200], "severity": "unknown"})
    return out


def verdict_of(hard: dict, jd: dict, case: dict | None = None) -> str:
    """代码层硬门优先于 judge 结论。

    顺序：硬门失败 → fail；judge 自判 fail → fail；评审没给出可用结果 → warn；
    judge 自判 warn 或任一维度 ≤3 → warn；代码层已知瑕疵（hard warn）→ 最多 warn；
    must_avoid 命中 → 按 avoid_hit_policy() 判 warn 或 fail；清单判 na（未验证）或存在
    major issue → warn；否则 pass。

    「未验证」与「已验证无问题」必须分开：na 与 refs_missing 同构，都压到 warn。
    case 缺省时不走清单通道（老报告没有清单，无法重算），保持原判。
    """
    if hard.get("hard_fail"):
        return "fail"
    if jd.get("verdict") == "fail":
        return "fail"
    if not jd.get("raw_ok"):
        return "warn"
    if jd.get("verdict") == "warn":
        return "warn"
    weak = [k for k, v in (jd.get("scores") or {}).items() if isinstance(v, int) and v <= 3]
    if weak or hard.get("warn"):
        return "warn"
    if case is not None:
        chk = normalize_checks(jd, case)
        # avoid_hit 先判：EVAL_AVOID_HIT=fail 时必须能升到 fail，不能被 major 的 warn 掩盖。
        if chk["avoid_hit"]:
            return "fail" if avoid_hit_policy() == "fail" else "warn"
        if chk["na"]:
            return "warn"
    if normalize_issues(jd)["major"]:
        return "warn"
    return "pass"


def main():
    run = sys.argv[1] if len(sys.argv) > 1 else None
    if not run:
        print(__doc__)
        sys.exit(2)
    sid = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    board = json.load(open(os.path.join(run, "storyboard.json")))
    sc = next(s for s in board["scenes"] if s["id"] == sid)
    video = os.path.join(run, f"scene_{sid}_take0.mp4")
    ref = next((os.path.join(run, n) for n in config.CHARREF_CANDIDATES
                if os.path.isfile(os.path.join(run, n))), None)
    lines = oneshot_lines(sc)
    case = {"case_id": f"{os.path.basename(run)}#s{sid}t0", "scene_prompt": sc.get("scene_prompt", ""),
            "dialogue_expected": "".join(lines), "refs": [ref] if ref else [],
            "resolution": config.ONESHOT_RESOLUTION, "ratio": config.ONESHOT_RATIO,
            "audio_expected": config.ONESHOT_AUDIO, "expected_duration": oneshot_duration(sc),
            "must_contain": [], "must_avoid": [], "focus": ""}
    hard = hard_checks(case, video)
    jd = judge(case, video, hard)
    print(json.dumps({"hard": hard, "judge": jd, "verdict": verdict_of(hard, jd)},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
