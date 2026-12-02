"""读取两端点的指标 JSON，输出并排对比表（Markdown）。用法：compare.py a.json b.json [--md out.md]"""
import json
import sys

LABELS = {"wuying": "无影网关", "bj_test": "百炼北京 TEST", "cn_test": "百炼北京 CN_TEST", "token_plan": "Token Plan（新加坡）"}


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def rows(a, b):
    oa, ob = a["overall"], b["overall"]
    sa, sb = a["steady"], b["steady"]
    out = []

    def add(name, va, vb, fmt="{:.2f}", better=None):
        out.append((name, fmt.format(va), fmt.format(vb), better))

    add("实际达到 TPM（全程均值）", a["avg_tpm"], b["avg_tpm"], "{:,.0f}")
    add("峰值 TPM（30s 窗）", a["peak_tpm"], b["peak_tpm"], "{:,.0f}")
    add("峰值 RPM（30s 窗）", a["peak_rpm"], b["peak_rpm"], "{:,.0f}")
    add("成功轮次 / 失败轮次", oa["ok"], ob["ok"], "{:,}")
    out.append(("失败轮次", str(oa["fail"]), str(ob["fail"]), None))
    out.append(("取消在途（排空期）", str(a["cancelled_inflight"]), str(b["cancelled_inflight"]), None))
    add("成功率", oa["ok"] / max(oa["turns"], 1) * 100, ob["ok"] / max(ob["turns"], 1) * 100, "{:.2f}%")
    out.append(("", "", "", None))
    out.append(("TTFT · 全部轮次", "", "", None))
    for p in ("avg", "p50", "p90", "p95", "p99"):
        add(f"  TTFT {p} (s)", oa[f"ttft_{p}"], ob[f"ttft_{p}"])
    out.append(("TTFT · steady（剔除爬坡/排空）", "", "", None))
    for p in ("avg", "p50", "p90", "p95", "p99"):
        add(f"  TTFT {p} (s)", sa[f"ttft_{p}"], sb[f"ttft_{p}"])
    for p in ("p50", "p90", "p99"):
        add(f"  端到端延迟 {p} (s)", sa[f"latency_{p}"], sb[f"latency_{p}"])
    out.append(("", "", "", None))
    add("TPOT p50 (ms) · steady", sa["tpot_p50"], sb["tpot_p50"])
    add("TPOT p90 (ms) · steady", sa["tpot_p90"], sb["tpot_p90"])
    add("单请求生成速度 avg (tok/s) · steady", sa["tps_avg"], sb["tps_avg"], "{:.1f}")
    add("聚合生成速度 (tok/s) · steady", sa["gen_speed"], sb["gen_speed"], "{:.1f}")
    add("缓存命中率 · 全部轮次", oa["cache_rate"], ob["cache_rate"], "{:.2f}%")
    add("缓存命中率 · steady", sa["cache_rate"], sb["cache_rate"], "{:.2f}%")
    add("平均输入 tokens", oa["avg_prompt"], ob["avg_prompt"], "{:,.0f}")
    add("平均输出 tokens", oa["avg_output"], ob["avg_output"], "{:,.0f}")
    return out


def main():
    a, b = load(sys.argv[1]), load(sys.argv[2])
    la, lb = LABELS.get(a["profile"], a["profile"]), LABELS.get(b["profile"], b["profile"])
    lines = [f"| 指标 | {la} | {lb} |", "|---|---|---|"]
    for name, va, vb, _ in rows(a, b):
        lines.append(f"| {name} | {va} | {vb} |")
    text = "\n".join(lines)
    print(text)
    if "--md" in sys.argv:
        with open(sys.argv[sys.argv.index("--md") + 1], "w", encoding="utf-8") as f:
            f.write(text + "\n")


if __name__ == "__main__":
    main()
