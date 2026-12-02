"""并排对比多份阶梯压测 JSON 的逐级指标（Markdown）。
用法：compare_steps.py a.json b.json [c.json ...] [--md out.md]"""
import json
import sys

LABELS = {"wuying": "无影网关", "bj_test": "百炼北京 TEST", "cn_test": "百炼北京 CN_TEST",
          "token_plan": "Token Plan（新加坡）"}


def label(d):
    return f"{LABELS.get(d['profile'], d['profile'])} · {d['model']}"


def main():
    paths = [p for p in sys.argv[1:] if not p.startswith("--") and not p.endswith(".md")]
    data = [json.load(open(p, encoding="utf-8")) for p in paths]
    heads = [label(d) for d in data]
    cols = [
        ("实际 TPM", lambda s: f"{s['tpm'] / 1e6:.1f}M"),
        ("并发（中位数）", lambda s: f"{s['conc']}"),
        ("成功率", lambda s: f"{s['success_rate']:.2f}%"),
        ("TTFT P50", lambda s: f"{s['ttft_p50']:.2f} s"),
        ("TTFT P90", lambda s: f"{s['ttft_p90']:.2f} s"),
        ("TTFT P99", lambda s: f"{s['ttft_p99']:.2f} s"),
        ("TPOT P50", lambda s: f"{s['tpot_p50']:.2f} ms"),
        ("生成速度", lambda s: f"{s['tps_avg']:.0f} tok/s"),
        ("缓存命中率", lambda s: f"{s['cache_rate']:.2f}%"),
    ]
    lines = ["| 目标 TPM | 指标 | " + " | ".join(heads) + " |", "|---|---|" + "---|" * len(data)]
    for i in range(len(data[0]["steps"])):
        for name, fn in cols:
            vals = []
            for d in data:
                s = d["steps"][i] if i < len(d["steps"]) else None
                vals.append(fn(s) if s else "-")
            lines.append(f"| {data[0]['steps'][i]['target_tpm'] / 1e6:.0f}M | {name} | " + " | ".join(vals) + " |")
    text = "\n".join(lines)
    print(text)
    if "--md" in sys.argv:
        with open(sys.argv[sys.argv.index("--md") + 1], "w", encoding="utf-8") as f:
            f.write(text + "\n")


if __name__ == "__main__":
    main()
