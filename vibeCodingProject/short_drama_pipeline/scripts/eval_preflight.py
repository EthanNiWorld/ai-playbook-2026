"""pre-flight 闸门判别能力评测（零视频成本，不产生视频计费）。

为什么需要它：pre-flight 的两个优化（参考图标准化 + 场景可实现性闸门）本质是
"用 VLM 做判断"，既会误杀也会漏检。没有 eval 就回答不了"到底拦对了没有"，
只能凭感觉调 prompt——而闸门一旦误杀就会挡住正常生产，漏检则等于白做。

评什么：
- 判别能力：正例是否放行（误杀率）、反例是否被拦截（召回率）
- 分层看：block（真正会挡住提交）与 warn（只提醒）分开统计
- compare 子命令的同一性判断：正例 same=true、反例 same=false

用例集：scripts/preflight_cases.json（反例来自 2026-12-13 石桥短剧实测踩坑 + 构造）

不评什么：参考图标准化（自动裁头部近照）对"近景变脸"的实际改善——那需要真跑
视频做 A/B（见 README 的 eval-based-loop），本脚本只覆盖闸门自身的判别能力。

用法：
  .venv/bin/python -u scripts/eval_preflight.py
  .venv/bin/python -u scripts/eval_preflight.py --only N1,N2
"""
import argparse
import copy
import json
import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config
from preflight_faces import OUT_DIR, compare, scene_check

CASES_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                          "preflight_cases.json")
EVAL_DIR = os.path.join(OUT_DIR, "eval_cases")


def apply_mutate(board, m):
    """按用例描述对基准分镜做变异，生成反例分镜。"""
    board = copy.deepcopy(board)
    sc = next((s for s in board["scenes"] if s.get("id") == m["scene"]), None)
    if sc is None:
        raise ValueError(f"分镜里没有场景 {m['scene']}")
    op = m["op"]
    if op == "drop_between":
        p = sc["scene_prompt"]
        i = p.find(m["start"])
        j = p.find(m["end"], i + 1) if i >= 0 else -1
        if i < 0 or j < 0:
            raise ValueError(f"drop_between 锚点未命中：{m['start']} / {m['end']}")
        sc["scene_prompt"] = p[:i] + p[j:]
    elif op == "replace":
        p = sc["scene_prompt"]
        if m["find"] not in p:
            raise ValueError(f"replace 锚点未命中：{m['find']}")
        sc["scene_prompt"] = p.replace(m["find"], m["replace"], 1)
    elif op == "set_field":
        sc[m["field"]] = m["value"]
    else:
        raise ValueError(f"未知变异操作：{op}")
    return board


def run_case(case, base_board, base_images):
    """跑单个用例，返回结果字典。"""
    res = {"id": case["id"], "kind": case["kind"], "check": case["check"],
           "desc": case["desc"]}
    if case["check"] == "scene":
        board = base_board
        if case.get("mutate"):
            board = apply_mutate(base_board, case["mutate"])
        os.makedirs(EVAL_DIR, exist_ok=True)
        tmp = os.path.join(EVAL_DIR, f"{case['id']}.json")
        with open(tmp, "w") as f:
            json.dump(board, f, ensure_ascii=False, indent=2)
        images = case.get("images") or base_images
        issues = scene_check(tmp, images)
        types = sorted({i["type"] for i in issues})
        res["issues"] = issues
        res["types"] = types
        res["has_block"] = any(i["severity"] == "block" for i in issues)
        if case["kind"] == "positive":
            res["pass"] = not res["has_block"]
            res["verdict"] = "放行" if res["pass"] else "误杀"
        else:
            hit = set(case.get("expect_types") or []) & set(types)
            res["pass"] = bool(hit)
            res["verdict"] = "拦截" if res["pass"] else "漏检"
            res["hit_types"] = sorted(hit)
    else:  # compare
        data = compare(case["before"], case["after"]) or {}
        res["same"] = data.get("same")
        res["summary"] = data.get("summary", "")
        res["pairs"] = data.get("pairs") or []
        res["pass"] = (data.get("same") is case.get("expect_same"))
        res["verdict"] = "判对" if res["pass"] else "判错"
    return res


def main():
    ap = argparse.ArgumentParser(description="pre-flight 闸门判别能力评测")
    ap.add_argument("--only", default=None, help="只跑指定用例，逗号分隔")
    args = ap.parse_args()
    if not config.check_credentials():
        return 1

    with open(CASES_PATH) as f:
        spec = json.load(f)
    with open(spec["base_storyboard"]) as f:
        base_board = json.load(f)
    cases = spec["cases"]
    if args.only:
        want = {c.strip() for c in args.only.split(",")}
        cases = [c for c in cases if c["id"] in want]

    results = []
    for case in cases:
        print(f"\n===== {case['id']}（{case['kind']}）{case['desc']} =====", flush=True)
        try:
            results.append(run_case(case, base_board, spec["base_images"]))
        except Exception as e:  # 单个用例失败不中断整体评测
            print(f"❌ 用例执行异常：{type(e).__name__}: {e}")
            results.append({"id": case["id"], "kind": case["kind"], "check": case["check"],
                            "desc": case["desc"], "pass": False, "verdict": "异常",
                            "error": f"{type(e).__name__}: {e}"})

    pos = [r for r in results if r["kind"] == "positive"]
    neg = [r for r in results if r["kind"] == "negative"]
    fp = [r for r in pos if not r["pass"]]
    fn = [r for r in neg if not r["pass"]]
    print("\n" + "=" * 60)
    print(f"正例 {len(pos)} 条，误杀 {len(fp)} 条；反例 {len(neg)} 条，漏检 {len(fn)} 条")
    for r in results:
        print(f"  {'✅' if r['pass'] else '❌'} {r['id']:>3} {r['verdict']:<4} {r['desc'][:40]}")
    report = {
        "ts": datetime.now().strftime("%Y%m%d_%H%M%S"),
        "n_positive": len(pos), "n_negative": len(neg),
        "false_positive": [r["id"] for r in fp],
        "false_negative": [r["id"] for r in fn],
        "results": results,
    }
    os.makedirs(OUT_DIR, exist_ok=True)
    path = os.path.join(OUT_DIR, "eval_report.json")
    with open(path, "w") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(f"\n报告 → {path}")
    return 0 if not fp and not fn else 1


if __name__ == "__main__":
    sys.exit(main())
