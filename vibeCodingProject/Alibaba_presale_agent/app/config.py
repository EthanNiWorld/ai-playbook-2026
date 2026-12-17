"""
配置管理 — 环境变量、路径、默认值（所有路径动态推导，无硬编码绝对路径）
"""

import os
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:  # 未装 python-dotenv 时退化为仅读进程环境变量
    load_dotenv = None

# 项目根目录 = app/ 的上一级
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# 项目本地 .env（可选；不存在则静默跳过）
if load_dotenv:
    load_dotenv(PROJECT_ROOT / ".env")

# ── 知识来源（GitHub 仓库的两个目录）──
# 注：以下均用 `or 默认值` 而非 getenv 的第二个参数 —— Docker Compose 会把未设置的
# 变量透传为空字符串，此时 getenv 会返回 "" 而不是默认值。
REPO_URL = os.getenv("KNOWLEDGE_REPO_URL") or "https://github.com/EthanNiWorld/ai-playbook-2026.git"


def get_repo_url() -> str:
    """知识库仓库 URL（允许测试时替换）"""
    return REPO_URL

REPO_BROWSE_URL = REPO_URL.replace(".git", "").rstrip("/")
SPARSE_DIRS = (
    "alibaba-ai-hub",
    "knowledge",  # 含 ai-general-notes 与各厂商权威文档（deepseek/moonshot/…），
    # 选型/对比题需要它们；曾只收 ai-general-notes 导致 deepseek-v-series.md
    # 从未入库，模型只能凭记忆写规格（2026-11-10 实测事故）。
)
# 索引排除目录（相对仓库根的路径前缀）。sales-tools 存放售前话术稿与交互式工具
# 物料，不是权威事实文档，混入召回会与 maas/*.md 权威文档抢 top1——2026-12-18
# 实测 happywan 话术稿以 43.2 分抢走「Wan3.0-Video 支持哪些分辨率」的 top1
# （maas/happywan.md 36.2 分排第二）。需要把话术稿也纳入检索时设
# KB_INDEX_INCLUDE_SALES_TOOLS=1。
KB_EXCLUDE_DIRS = (
    ()
    if (os.getenv("KB_INDEX_INCLUDE_SALES_TOOLS") or "").strip().lower() in ("1", "true", "yes")
    else ("alibaba-ai-hub/maas/sales-tools",)
)
# 克隆模式下距上次同步超过该小时数才自动 git pull（手动同步不受限）
KB_SYNC_INTERVAL_HOURS = float(os.getenv("KB_SYNC_INTERVAL_HOURS") or "24")

# ── 价格校验 ──
# 口径：阿里云国际站（新加坡节点）USD 列表价。
# 信源顺序（用户 2026-12-04 指定）：QwenCloud 官方模型广场为主，alibabacloud.com
# 国际站定价页/模型详情页为第二信源。
# 模型广场是 JS 渲染页，程序化读取走其背后的官方结构化目录（匿名可读 JSON）：实时
# 在售目录 + 逐型号单价，新型号上架当天即可查；文档页当天可能缺行，且后续可能下线，
# 任何路径都不得强依赖它（取不到即降级）。
QWENCLOUD_MODELS_URL = "https://www.qwencloud.com/models?region={region}"
QWENCLOUD_MODEL_URL = "https://www.qwencloud.com/models/{model}?region={region}"
PRICE_PAGE_URL = "https://www.alibabacloud.com/help/en/model-studio/model-pricing"
PRICE_PAGE_TTL_HOURS = float(os.getenv("PRICE_PAGE_TTL_HOURS", "6"))
# 抓取失败时过期缓存的最长沿用时长（小时）：源站长期不可达或页面下线后，
# 不再拿陈旧快照当官方价报价（短时抖动仍由过期缓存兜底）。
PRICE_STALE_MAX_HOURS = float(os.getenv("PRICE_STALE_MAX_HOURS", "72"))


def get_data_dir() -> Path:
    """运行时数据目录（知识库克隆、缓存、SQLite），Docker 中挂载为卷"""
    d = PROJECT_ROOT / "data"
    d.mkdir(exist_ok=True)
    return d


def get_cache_dir() -> Path:
    c = get_data_dir() / "cache"
    c.mkdir(exist_ok=True)
    return c


def get_db_path() -> Path:
    return get_data_dir() / "qa.db"


def get_llm_config() -> dict:
    """LLM 调用配置（DASHSCOPE_API_KEY 优先，兼容 _INTL 后缀变量名）"""
    return {
        "api_key": os.getenv("DASHSCOPE_API_KEY") or os.getenv("DASHSCOPE_API_KEY_INTL", ""),
        "base_url": os.getenv("DASHSCOPE_BASE_URL")
        or "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "model": os.getenv("QA_MODEL") or "qwen4-max",
    }


def get_tavily_api_key() -> str:
    """Tavily Key（空表示未配置，联网搜索降级为 DuckDuckGo）"""
    return os.getenv("TAVILY_API_KEY", "")


# ── 价格分享卡片（OSS 私有 Bucket + 24h 签名链接）──
# 变量名沿用工作区 .env 既有约定（与 cosyvoice_demo 共用同一对受限 RAM key）
OSS_SHARE_PREFIX = "presale-agent/price-cards/"


def get_oss_config() -> dict:
    """OSS 配置（key 为空表示未配置，分享卡片工具返回 error 由 LLM 说明）"""
    return {
        "key_id": os.getenv("oss_AccessKey_ID", ""),
        "key_secret": os.getenv("oss_AccessKey_key", ""),
        "bucket": os.getenv("OSS_BUCKET_NAME") or "Bucket_for_ai_project",
        "endpoint": os.getenv("OSS_ENDPOINT") or "https://oss-cn-beijing.aliyuncs.com",
        "prefix": OSS_SHARE_PREFIX,
    }


def get_admin_token() -> str:
    """后台保护令牌（空表示未启用口令，此时后台接口只对本机回环请求放行）"""
    return os.getenv("ADMIN_TOKEN", "")


# ── 应用层限流 ──
# nginx limit_req 是第一道闸（按连接对端 IP）；这里按提问者 IP 再做一道，
# 阈值高于正常人工使用：只拦脚本刷量，不拦排队追问与语音分段识别。
# 每项为「每 IP 每分钟请求数」，0 表示关闭该项。
def get_rate_limits() -> dict:
    return {
        "chat": int(os.getenv("RATE_CHAT_PER_MIN") or 30),
        # 录音每 4 秒送识别一段，60 秒录音 ≈ 15 次请求，上限需高于此
        "asr": int(os.getenv("RATE_ASR_PER_MIN") or 90),
        "report": int(os.getenv("RATE_REPORT_PER_MIN") or 6),
    }


def get_chat_max_concurrency() -> int:
    """同时在答的提问流上限（超过的排队等待，等不到再拒绝），0 表示不限制"""
    return int(os.getenv("CHAT_MAX_CONCURRENCY") or 16)
