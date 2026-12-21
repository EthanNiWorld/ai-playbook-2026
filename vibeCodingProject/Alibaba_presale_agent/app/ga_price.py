"""
GA 全球加速价格 — 确定性数值层（与 ecs_price / price_verifier 同级，数字不经模型）
==========================================================================
数据源：阿里云国际站官方计费文档（2026-12-21 抓取核对，USD 目录价）：
  - 计费总览  https://www.alibabacloud.com/help/en/ga/billing-overview
  - 包年包月  https://www.alibabacloud.com/help/en/ga/billing-of-bandwidth-plans/
  - 按量付费  https://www.alibabacloud.com/help/en/ga/pay-by-data-transfer-1/

为什么是静态表而不是实时询价：ECS 那套计算器询价接口（buy-api
getLightWeightPrice2）在 GA 上不可用——2026-12-21 实测 commodityCode=ga_intl
返回 ARTICLE_STATUS_IS_INVALID（商品不是上架状态），其余候选码 ARTICLE_NOT_FOUND。
GA 的目录价本身是固定档位表（实例费 + 规格档 + CU 单价 + CDT 流量单价），
不随地域变化，因此用文档目录价表即可；时效性靠 PRICED_AT 标注 + 定期复核，
不得由模型凭记忆补数或改写。

口径提醒（回答时必须带到）：「GA 1Gbps」不是单一价格——1Gbps 是规格档的最大
带宽或带宽包的峰值，总价还取决于计费方式、加速地域、后端地域、是否跨境、
带宽类型，缺这些信息时只能给分项单价，不能给总价。
"""

import logging
import re

log = logging.getLogger("ga_price")

PRICED_AT = "2026-12-21"
BILLING_OVERVIEW_URL = "https://www.alibabacloud.com/help/en/ga/billing-overview"
SUBSCRIPTION_URL = "https://www.alibabacloud.com/help/en/ga/billing-of-bandwidth-plans/"
PAYG_URL = "https://www.alibabacloud.com/help/en/ga/pay-by-data-transfer-1/"

# ---------------------------------------------------------------- 包年包月
# 实例费：标准型与基础型都收，公式 = 单价 × 购买时长（月）
SUB_INSTANCE_FEE_USD_MONTH = 15.0

# 规格费：仅包月「标准型」实例收，按规格档（加速地域数 / 最大带宽 / 最大并发连接数）。
# 文档注明 Large III 及以上默认不可购买，需联系客户经理申请。
SPEC_TIERS: list[dict] = [
    {"name": "Small I", "regions": "1", "bw_mbps": 20, "conn": 5_000, "usd_month": 150},
    {"name": "Small II", "regions": "2", "bw_mbps": 40, "conn": 10_000, "usd_month": 300},
    {"name": "Small III", "regions": "3", "bw_mbps": 60, "conn": 15_000, "usd_month": 450},
    {"name": "Medium I", "regions": "5", "bw_mbps": 100, "conn": 25_000, "usd_month": 750},
    {"name": "Medium II", "regions": "8", "bw_mbps": 160, "conn": 40_000, "usd_month": 1_200},
    {"name": "Medium III", "regions": "10", "bw_mbps": 200, "conn": 50_000, "usd_month": 1_500},
    {"name": "Large I", "regions": "全部", "bw_mbps": 400, "conn": 100_000, "usd_month": 3_000},
    {"name": "Large II", "regions": "全部", "bw_mbps": 600, "conn": 150_000, "usd_month": 4_500},
    {"name": "Large III", "regions": "全部", "bw_mbps": 800, "conn": 200_000, "usd_month": 6_000},
    {"name": "Large IV", "regions": "全部", "bw_mbps": 1_000, "conn": 250_000, "usd_month": 7_500},
    {"name": "Large V", "regions": "全部", "bw_mbps": 1_200, "conn": 300_000, "usd_month": 9_000},
    {"name": "Large VI", "regions": "全部", "bw_mbps": 1_400, "conn": 350_000, "usd_month": 10_500},
    {"name": "Large VII", "regions": "全部", "bw_mbps": 1_600, "conn": 400_000, "usd_month": 12_000},
    {"name": "Large VIII", "regions": "全部", "bw_mbps": 1_800, "conn": 450_000, "usd_month": 13_500},
    {"name": "Ultra-large I", "regions": "全部", "bw_mbps": 2_000, "conn": 500_000, "usd_month": 15_000},
    {"name": "Ultra-large II", "regions": "全部", "bw_mbps": 4_000, "conn": 1_000_000, "usd_month": 30_000},
]
# Large III 及以上需申请，默认购买页不提供
_TIER_APPLY_FROM = "Large III"

# 带宽包：基础带宽包 = 单价(USD/Mbps/月) × 峰值带宽 × 时长。
# 官方文档未给单价表，只在计费示例里给出「2 Mbps 标准加速 = 60 USD/月」，
# 反推约 30 USD/Mbps/月 —— 只能当参考值，答复必须标注「以购买页为准」。
BW_PLAN_UNIT_USD_MBPS_MONTH = 30.0
BW_PLAN_UNIT_IS_ESTIMATE = True
BW_PLAN_TYPES = {
    "standard": "标准加速（默认加速范围：中国内地）",
    "enhanced": "增强加速（默认加速范围：中国内地）",
    "premium": "精品加速（默认加速范围：海外）",
}

# ---------------------------------------------------------------- 按量付费
PAYG_INSTANCE_FEE_USD_HOUR = 0.02          # 标准型 + 基础型
CU_UNIT_PRICE_USD_HOUR = 0.057             # 仅标准型；当前仅「数据处理 CU」计费
# CU 折算系数（指标 ÷ 系数 = CU 数）；目前只有数据处理维度计费
CU_COEFFICIENTS = {
    "tcp": {"new_conn_per_sec": 800, "concurrent_conn_per_min": 100_000, "data_gb_per_hour": 1},
    "udp": {"new_conn_per_sec": 400, "concurrent_conn_per_min": 50_000, "data_gb_per_hour": 1},
    "https": {"new_conn_per_sec": 25, "concurrent_conn_per_min": 3_000, "data_gb_per_hour": 1},
}
# 数据传输费（经 CDT 结算）
CDT_PRICES_USD_GB = [
    ("跨境流量（精品带宽跨境加速 Premium Bandwidth）", 0.96),
    ("跨境流量（专线跨地域加速 Leased Line）", 0.80),
]
# 文档计费示例中的中国内地单价（仅示例口径，实际按地域档分表）
CDT_EXAMPLE_USD_GB = [
    ("中国内地互联网流量（示例）", 0.118),
    ("中国内地跨地域流量（示例）", 0.072),
]

# GA 资源包（预付费抵扣包，按 CU 计价；可抵扣实例费与 CU 费，不抵扣流量费）
RESOURCE_PLANS = [
    {"cu": 1_000, "usd": 56, "instance_days": 30, "data_gb": 740},
    {"cu": 5_000, "usd": 273, "instance_days": 90, "data_gb": 4_240},
    {"cu": 10_000, "usd": 541, "instance_days": 365, "data_gb": 6_930},
    {"cu": 50_000, "usd": 2_622, "instance_days": 365, "data_gb": 46_900},
]

_BW_RE = re.compile(r"(?i)^\s*(\d+(?:\.\d+)?)\s*(g|gbps|gbit|gb|m|mbps|mbit|mb)?\s*$")


def parse_bandwidth_mbps(raw: str) -> int | None:
    """口语带宽归一：'1Gbps' / '1 G' / '200Mbps' / '200' → Mbps 整数。

    无单位时按 Mbps 处理（GA 规格档与带宽包都以 Mbps 为单位）。
    """
    m = _BW_RE.match(str(raw or ""))
    if not m:
        return None
    val = float(m.group(1))
    unit = (m.group(2) or "m").lower()
    if unit.startswith("g"):
        val *= 1000
    if val <= 0:
        return None
    return int(round(val))


def find_tier(bw_mbps: int) -> dict | None:
    """按「最大带宽 ≥ 需求」的最小档取规格档；超出最高档返回 None。"""
    for t in SPEC_TIERS:
        if t["bw_mbps"] >= bw_mbps:
            return t
    return None


def _usd(v: float) -> str:
    return f"${v:,.2f}"


def _tier_rows(tiers: list[dict]) -> str:
    rows = []
    for t in tiers:
        apply_note = "（需申请）" if _needs_apply(t["name"]) else ""
        rows.append(
            f"| {t['name']}{apply_note} | {t['regions']} | {_bw_label(t['bw_mbps'])} "
            f"| {t['conn']:,} | {_usd(t['usd_month'])} |"
        )
    return "\n".join(rows)


def _needs_apply(tier_name: str) -> bool:
    """Large III 及以上默认不可购买，需联系客户经理申请。"""
    order = [t["name"] for t in SPEC_TIERS]
    try:
        return order.index(tier_name) >= order.index(_TIER_APPLY_FROM)
    except ValueError:
        return False


def _bw_label(mbps: int) -> str:
    return f"{mbps / 1000:g} Gbps" if mbps >= 1000 else f"{mbps} Mbps"


def render_subscription_md(bw_mbps: int | None, months: int,
                          plan_mbps: int, plan_type: str) -> str:
    parts = ["#### GA 全球加速 · 包年包月官方目录价（国际站 USD）"]
    parts.append("| 规格档 | 加速地域数 | 最大带宽 | 最大并发连接 | 规格费（USD/月） |")
    parts.append("|---|---|---|---|---|")
    if bw_mbps:
        tier = find_tier(bw_mbps)
        if tier is None:
            return (
                f"GA 规格档最高支持 {_bw_label(SPEC_TIERS[-1]['bw_mbps'])}，"
                f"「{_bw_label(bw_mbps)}」超出目录范围，请联系客户经理确认。"
                f"核对入口：{SUBSCRIPTION_URL}"
            )
        parts.append(_tier_rows([tier]))
        subtotal = (SUB_INSTANCE_FEE_USD_MONTH + tier["usd_month"]) * months
        parts.append(
            f"\n- 实例费：{_usd(SUB_INSTANCE_FEE_USD_MONTH)} /月（标准型与基础型都收）\n"
            f"- 规格费：{_usd(tier['usd_month'])} /月（仅标准型，{tier['name']} 档）\n"
            f"- **小计（不含带宽包）：{_usd(subtotal)} / {months} 个月**"
        )
    else:
        parts.append(_tier_rows(SPEC_TIERS))
        parts.append(
            f"\n- 实例费：{_usd(SUB_INSTANCE_FEE_USD_MONTH)} /月（标准型与基础型都收）\n"
            "- 规格费：按上表规格档计，仅包月标准型收取；基础型无规格费"
        )

    if plan_mbps > 0:
        unit = BW_PLAN_UNIT_USD_MBPS_MONTH
        fee = unit * plan_mbps * months
        label = BW_PLAN_TYPES.get(plan_type, "（未指定带宽类型）")
        parts.append(
            f"- 基础带宽包：{_bw_label(plan_mbps)} × {label} ≈ {_usd(fee)} / {months} 个月"
            f"（按官方计费示例反推单价 {_usd(unit)}/Mbps/月，**实际以购买页为准**）"
        )
    else:
        parts.append(
            "- 带宽包：**另计**。包月实例必须购买并绑定基础带宽包"
            "（= 单价 USD/Mbps/月 × 峰值带宽 × 时长）；涉及中国内地与海外互通时"
            "还需叠加跨境加速带宽包。"
        )
    parts.append(
        f"\n说明：以上为国际站 USD 目录价（不含账号/商务折扣），核对日期 {PRICED_AT}；"
        f"Large III 及以上规格档需联系客户经理申请。"
        f"计费口径：{BILLING_OVERVIEW_URL}；包月单价：{SUBSCRIPTION_URL}"
    )
    return "\n".join(parts)


def render_payg_md() -> str:
    parts = ["#### GA 全球加速 · 按量付费官方目录价（国际站 USD）"]
    parts.append(
        f"- 实例费：{_usd(PAYG_INSTANCE_FEE_USD_HOUR)} /小时（标准型与基础型都收，"
        "按实例存在时长计，不足 1 小时按 1 小时）\n"
        f"- CU 费：{_usd(CU_UNIT_PRICE_USD_HOUR)} /CU/小时（**仅标准型**；"
        "每小时按新连接 / 并发连接 / 数据处理 / 规则评估四项折算后取最大值，"
        "**当前仅数据处理 CU 计费**，1 CU ≈ 1 GB/小时处理量）\n"
        "- 数据传输费：经 CDT 结算，按地域档与流量计（见下表）"
    )
    parts.append("| 流量类型 | 单价（USD/GB） |")
    parts.append("|---|---|")
    for name, price in CDT_PRICES_USD_GB + CDT_EXAMPLE_USD_GB:
        parts.append(f"| {name} | {_usd(price)} |")
    parts.append("| GA 资源包 | 价格（USD） | 约可抵扣实例费 | 约可抵扣数据处理 CU |")
    parts.append("|---|---|---|---|")
    for p in RESOURCE_PLANS:
        parts.append(
            f"| {p['cu']:,} CU | {_usd(p['usd'])} | {p['instance_days']} 天 "
            f"| {p['data_gb']:,} GB |"
        )
    parts.append(
        f"\n说明：资源包可抵扣按量实例费与 CU 费，**不抵扣数据传输费**；"
        f"以上为国际站 USD 目录价（不含账号/商务折扣），核对日期 {PRICED_AT}。"
        f"计费口径：{BILLING_OVERVIEW_URL}；按量单价：{PAYG_URL}"
    )
    return "\n".join(parts)


def query_ga_price(billing_method: str = "", bandwidth: str = "",
                   months: int = 1, bandwidth_plan_mbps: int = 0,
                   bandwidth_type: str = "") -> dict:
    """问答主入口：返回 {"evidence_md", "sources"} 或 {"error": 引导话术}。

    billing_method: subscription / payg / ""（空 = 两种都给）
    bandwidth:      口语带宽（如 1Gbps），用于匹配包月规格档；可为空
    months:         包月时长（月）
    bandwidth_plan_mbps: 包月基础带宽包峰值（Mbps），0 = 不计带宽包
    bandwidth_type:      standard / enhanced / premium
    """
    bm = (billing_method or "").strip().lower()
    if bm not in ("", "subscription", "payg"):
        return {"error": "billing_method 只能是 subscription（包年包月）、payg（按量付费）"
                         "或留空（两种都给出）。请向用户确认计费方式。"}

    bw = parse_bandwidth_mbps(bandwidth) if bandwidth else None
    if bandwidth and bw is None:
        return {"error": f"带宽「{bandwidth}」无法识别，请给形如 1Gbps / 200Mbps 的写法。"}
    try:
        m = max(1, int(months or 1))
    except (TypeError, ValueError):
        m = 1
    try:
        plan = max(0, int(bandwidth_plan_mbps or 0))
    except (TypeError, ValueError):
        plan = 0
    btype = (bandwidth_type or "").strip().lower()
    if btype and btype not in BW_PLAN_TYPES:
        return {"error": "bandwidth_type 只能是 standard / enhanced / premium。"}

    blocks, sources = [], []
    if bm in ("", "subscription"):
        blocks.append(render_subscription_md(bw, m, plan, btype))
        sources.append({
            "title": f"GA 全球加速 · 包年包月计费（官方文档，核对 {PRICED_AT}）",
            "url": SUBSCRIPTION_URL,
            "kind": "official",
        })
    if bm in ("", "payg"):
        blocks.append(render_payg_md())
        sources.append({
            "title": f"GA 全球加速 · 按量付费计费（官方文档，核对 {PRICED_AT}）",
            "url": PAYG_URL,
            "kind": "official",
        })
    sources.append({
        "title": "GA 全球加速 · 计费总览（官方文档）",
        "url": BILLING_OVERVIEW_URL,
        "kind": "official",
    })

    caveat = (
        "\n\n> 报价前提：GA 价格取决于计费方式、加速地域、后端（终端节点组）地域、"
        "是否跨境、带宽类型与峰值。信息不全时只能给分项单价，"
        "不得给总价，也不得凭记忆补数。"
    )
    return {"evidence_md": "\n\n".join(blocks) + caveat, "sources": sources}
