"""
GA 全球加速价格模块 — 离线单测（不联网、不调 LLM）
运行: .venv/bin/python tests/test_ga_price.py

覆盖：带宽口语归一、规格档匹配、包月/按量渲染的关键数字、错误分支，
以及 price_verifier 不再把非模型产品问题判成「缺型号反问」。
价格数字直接断言官方文档目录价（2026-12-21 核对），防止表被改坏。
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

PASS, FAIL = 0, 0


def check(name: str, cond: bool, detail: str = ""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  ✅ {name}")
    else:
        FAIL += 1
        print(f"  ❌ {name}  {detail}")


def test_parse_bandwidth():
    print("[1] 带宽口语归一")
    from app import ga_price as ga

    check("1Gbps → 1000", ga.parse_bandwidth_mbps("1Gbps") == 1000)
    check("1 G → 1000", ga.parse_bandwidth_mbps("1 G") == 1000)
    check("1gbps 小写 → 1000", ga.parse_bandwidth_mbps("1gbps") == 1000)
    check("200Mbps → 200", ga.parse_bandwidth_mbps("200Mbps") == 200)
    check("无单位按 Mbps", ga.parse_bandwidth_mbps("500") == 500)
    check("2.5Gbps → 2500", ga.parse_bandwidth_mbps("2.5Gbps") == 2500)
    check("非法输入返回 None", ga.parse_bandwidth_mbps("1Gbps带宽") is None)
    check("空串返回 None", ga.parse_bandwidth_mbps("") is None)


def test_find_tier():
    print("[2] 规格档匹配（最小满足档）")
    from app import ga_price as ga

    check("20Mbps → Small I", ga.find_tier(20)["name"] == "Small I")
    check("1Gbps → Large IV", ga.find_tier(1000)["name"] == "Large IV")
    check("21Mbps → Small II", ga.find_tier(21)["name"] == "Small II")
    check("4000Mbps → Ultra-large II", ga.find_tier(4000)["name"] == "Ultra-large II")
    check("5000Mbps 超档返回 None", ga.find_tier(5000) is None)
    check("Large III 及以上标记需申请",
          ga._needs_apply("Large III") and ga._needs_apply("Ultra-large II")
          and not ga._needs_apply("Large II"))


def test_subscription_render():
    print("[3] 包年包月渲染")
    from app import ga_price as ga

    r = ga.query_ga_price(billing_method="subscription", bandwidth="1Gbps")
    md = r["evidence_md"]
    check("返回 sources 且均为 official",
          all(s["kind"] == "official" for s in r["sources"]) and len(r["sources"]) >= 1)
    check("含实例费 $15.00", "$15.00" in md)
    check("含 Large IV 规格费 $7,500.00", "$7,500.00" in md)
    check("含 1 个月小计 $7,515.00", "$7,515.00" in md, md[:200])
    check("带宽包未给峰值时标注另计", "带宽包" in md and "另计" in md)
    check("标注核对日期", ga.PRICED_AT in md)

    r12 = ga.query_ga_price(billing_method="subscription", bandwidth="1Gbps", months=12)
    check("12 个月小计 = 90,180", "$90,180.00" in r12["evidence_md"], r12["evidence_md"][:200])

    rp = ga.query_ga_price(billing_method="subscription", bandwidth="200Mbps",
                           bandwidth_plan_mbps=200, bandwidth_type="standard")
    check("带宽包按示例单价估算 200×30×1 = $6,000.00", "$6,000.00" in rp["evidence_md"])
    check("带宽包单价标注以购买页为准", "以购买页为准" in rp["evidence_md"])

    rall = ga.query_ga_price(billing_method="subscription")
    check("不给带宽时返回全档位表", "Ultra-large II" in rall["evidence_md"]
          and "Small I" in rall["evidence_md"])

    over = ga.query_ga_price(billing_method="subscription", bandwidth="10Gbps")
    check("超档给引导而非数字", "超出目录范围" in over["evidence_md"])


def test_payg_render():
    print("[4] 按量付费渲染")
    from app import ga_price as ga

    r = ga.query_ga_price(billing_method="payg")
    md = r["evidence_md"]
    check("实例费 $0.02 /小时", "$0.02" in md)
    check("CU 单价 $0.06（0.057 两位小数）", "$0.06" in md)
    check("跨境精品 $0.96", "$0.96" in md)
    check("跨境专线 $0.80", "$0.80" in md)
    check("资源包 1,000 CU $56.00", "$56.00" in md)
    check("资源包 50,000 CU $2,622.00", "$2,622.00" in md)
    check("说明资源包不抵扣流量费", "不抵扣数据传输费" in md)


def test_errors_and_both():
    print("[5] 参数校验与双口径")
    from app import ga_price as ga

    check("非法 billing_method 报错",
          "error" in ga.query_ga_price(billing_method="monthly"))
    check("非法 bandwidth 报错",
          "error" in ga.query_ga_price(bandwidth="一个G"))
    check("非法 bandwidth_type 报错",
          "error" in ga.query_ga_price(bandwidth_type="gold"))

    both = ga.query_ga_price(bandwidth="1Gbps")
    check("留空 billing_method 时两种口径都给",
          "包年包月" in both["evidence_md"] and "按量付费" in both["evidence_md"])
    check("带报价前提提醒", "不得给总价" in both["evidence_md"])


def test_clarify_guard():
    print("[6] 非模型产品不再走缺型号反问")
    from app import price_verifier as pv

    for q in ["GA-1Gbps 价格", "全球加速包月多少钱", "RDS MySQL 2核4G 价格",
              "OSS 存储价格", "GA 带宽包多少钱", "SLB 多少钱一个月"]:
        check(f"不反问: {q}", not pv.needs_model_clarify(q), "仍被判为缺型号")

    # 模型问题仍要反问（守卫不能误伤主链路）
    check("模型缺型号仍反问", pv.needs_model_clarify("模型价格是多少"))
    check("带型号不反问", not pv.needs_model_clarify("qwen4-max 价格"))

    # 非模型产品不做模型价格表的行级完整性审计（2026-12-21 线上 GA 被误报 incomplete）
    ga_md = "| GA 资源包 | 价格（USD） |\n|---|---|\n| 1,000 CU | $56.00 |"
    c = pv.audit_price_completeness("只给包月口径的回答", ga_md, "GA-1Gbps 价格")
    check("GA 题不做模型表完整性审计", c["checked"] is False and not c["missing_rows"])
    model_md = "| Region | 输入价格 |\n|---|---|\n| Singapore | $1.5 |"
    c2 = pv.audit_price_completeness("不含表格的回答", model_md, "qwen4-max 价格是多少")
    check("模型完整价格题仍做完整性审计",
          c2["checked"] is True and len(c2["missing_rows"]) == 1, str(c2))


def test_tool_registration():
    print("[7] 工具注册与执行")
    import asyncio

    from app import tools

    names = [t["function"]["name"] for t in tools.TOOLS]
    check("TOOLS 含 get_ga_price", "get_ga_price" in names)
    check("status_of 有提示", "GA" in tools.status_of("get_ga_price"))

    r = asyncio.run(tools.execute_tool("get_ga_price", '{"bandwidth": "1Gbps"}'))
    check("执行返回 official 证据",
          r.get("price_status") == "official" and "$7,515.00" in r.get("content", ""))
    check("执行带官方 sources",
          any(s.get("kind") == "official" for s in r.get("sources", [])))


if __name__ == "__main__":
    test_parse_bandwidth()
    test_find_tier()
    test_subscription_render()
    test_payg_render()
    test_errors_and_both()
    test_clarify_guard()
    test_tool_registration()
    print(f"\n通过 {PASS} / 失败 {FAIL}")
    sys.exit(1 if FAIL else 0)
