"""项目级配置：模型 ID、端点变量、质量阈值与输出目录。"""
from __future__ import annotations

from pathlib import Path

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parent
OUT_DIR = ROOT / "output"

# 凭证：北京业务空间 Key 与 workspace 端点必须同地域配对
KEY_ENV = "DASHSCOPE_API_KEY_CN_TEST"
URL_ENV = "DASHSCOPE_API_KEY_CN_URL"

# 模型：填词与导演用 qwen4-max；音乐 HappyShrimp 2.0；质检 qwen-audio ASR；视频 happywan-prime
TEXT_MODEL = "qwen4-max"
# 2026-12-30 起生图主用 qwen-image-3.5（上线当日切换），qwen-image-3.0 作降级
IMAGE_MODEL_CANDIDATES = ("qwen-image-3.5", "qwen-image-3.0")
MUSIC_MODEL = "happyshrimp-2.0"
ASR_MODEL = "qwen-audio-3.1-asr-flash"
VIDEO_MODEL = "happywan-prime"

# 旧脚本兼容默认值；主流水线由 capabilities.py + planner.py + 生产档位决定
VIDEO_RESOLUTION = "1080P"
MAX_SHOT_SECONDS = 45
MAX_SONG_SECONDS = 90

# ASR 质检口径：平均匹配率 ≥0.90 且无 <0.70 的行视为通过（唱歌 ASR 差异≠唱错，只抓漏句/加句/改词）
ASR_PASS_AVG = 0.90
ASR_LINE_MIN = 0.70
MAX_MUSIC_ATTEMPTS = 2  # 旧调用兼容；主流水线使用 ProductionProfile

# 防画面乱码：剧情招牌须显式要求清晰可读；零容错文字后期 PIL 叠加
NO_TEXT_RULE = (
    "默认不要出现字幕、注释、屏幕字、logo、水印。"
    "若剧情确需某个招牌或店名（如餐厅名），该招牌必须清晰锐利、真实可读、不变形，"
    "禁止用浅景深或运动模糊把它虚化；除这一处外不要额外添加其他文字。"
    "背景中原生存在的店铺招牌保持自然清晰，不要刻意涂抹或模糊。"
)
NEGATIVE_PROMPT = (
    "subtitle, caption, text overlay, watermark, logo, garbled text, distorted writing, "
    "random letters, unreadable text"
)


def load_credentials() -> tuple[str, str, str]:
    """返回 (api_key, host, compat_base)。host 用于原生异步接口，compat_base 用于兼容模式对话。"""
    env_path = None
    for parent in ROOT.parents:
        candidate = parent / ".env"
        if candidate.is_file():
            env_path = candidate
            break
    if env_path is None:
        raise SystemExit("未在向上目录找到 .env")
    env = dotenv_values(env_path)
    api_key = env.get(KEY_ENV) or ""
    ws_url = env.get(URL_ENV) or ""
    if not api_key or not ws_url:
        raise SystemExit(f".env 缺少 {KEY_ENV} 或 {URL_ENV}")
    import re

    match = re.match(r"^(https?://[^/]+)(/.*)?$", ws_url)
    if not match:
        raise SystemExit(f"{URL_ENV} 形态异常")
    host = match.group(1)
    # workspace 变量通常带 /compatible-mode/v1 后缀；原生接口需用 host + /api/v1/...
    compat_base = host + (match.group(2) if match.group(2) else "/compatible-mode/v1")
    return api_key, host, compat_base.rstrip("/")
