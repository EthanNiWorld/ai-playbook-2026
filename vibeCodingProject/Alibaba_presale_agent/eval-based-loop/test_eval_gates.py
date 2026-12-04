"""eval_harness 硬门与评审配置的离线回归：不访问服务、不联网、不调评审模型。

oracle 用真实目录响应的逐字节选（assets/qwencloud_catalog_20261203_sample.json）预置，
判据路径与 run 时一致（_load_oracle 之后的 cache_gate / region_gate）。

运行: .venv/bin/python eval-based-loop/test_eval_gates.py
"""

import json
import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import eval_harness as eh
import judge_quality as jq

# 夹具与 tests/test_self.py 共用，留在 tests/e2e/assets
_ASSETS = Path(__file__).resolve().parent.parent / "tests" / "e2e" / "assets"
_HEAD = (
    "| Region | 输入价格<br>(Input) | 缓存输入价格<br>(Cache Input) | 输出价格<br>(Output) "
    "| 显式缓存创建 5m<br>(Cache Write) | 显式缓存创建 1h<br>(Cache Write) | 备注 |\n|---|---|---|---|---|---|"
)


def _table(model, *rows):
    """拼一张与 verify_price 证据同构的标准价格表（表上方带型号标题行）"""
    title = f"**{model} · 官方定价页（每 1M tokens USD）**\n\n" if model else ""
    return title + _HEAD + "\n" + "".join(f"| {r} |\n" for r in rows)


def _oracle_from_fixture():
    data = json.loads(
        (_ASSETS / "qwencloud_catalog_20261203_sample.json").read_text(encoding="utf-8")
    )["data"]["Data"]
    prices = {}
    for group in data:
        for item in group["Items"]:
            prices[item["Model"]] = {
                p["Type"]: p["Price"] for p in item["Prices"] if p.get("Type")
            }
    return {"Singapore": prices}


class EvalGatesTest(unittest.TestCase):
    def setUp(self):
        self._saved = eh._ORACLE
        eh._ORACLE = _oracle_from_fixture()

    def tearDown(self):
        eh._ORACLE = self._saved

    def test_incident_placeholder_is_caught(self):
        """2026-12-03 事故原样：缓存列全是 — 但 price_status=official，旧硬门无感"""
        ans = _table("qwen4-max", "Singapore · International | $1.5 | — | $4.5 | — | —")
        self.assertEqual(eh.cache_gate(ans), ["qwen4-max@Singapore 缓存输入价为占位符"])

    def test_filled_cache_passes(self):
        ans = _table("qwen4-max", "Singapore · International | $1.5 | $0.075 | $4.5 | $1.875 | $3 | —")
        self.assertEqual(eh.cache_gate(ans), [])
        self.assertEqual(eh.region_gate(ans), [])

    def test_cache_write_placeholder_is_not_gated(self):
        """硬门只约束 Cache Input 列：目录没公布创建价的型号，Cache Write 留 — 是对的"""
        ans = _table("glm-5.3", "Singapore | $1.4 | $0.28 | $4.4 | — | —")
        self.assertEqual(eh.cache_gate(ans), [])

    def test_region_taken_from_row_label(self):
        ans = _table("deepseek-v4.1-flash",
                     "Singapore · International · idle hours | $0.15 | $0.003 | $0.6 | — | —",
                     "Singapore · International · busy hours | $0.3 | — | $1.2 | — | —")
        self.assertEqual(eh.cache_gate(ans), ["deepseek-v4.1-flash@Singapore 缓存输入价为占位符"])

    def test_no_oracle_cache_means_no_gate(self):
        """oracle 未公布缓存价的型号留 — 不算违规（不臆造要求）"""
        ans = _table("qwen3.8-livetranslate-flash-realtime",
                     "Singapore · International | $7.5 | — | $0.55 | — | —")
        self.assertEqual(eh.cache_gate(ans), [])

    def test_unknown_region_or_model_is_skipped(self):
        ans = _table("qwen4-max", "Germany (Frankfurt) | $1.413 | — | $4.24 | — | —")
        self.assertEqual(eh.cache_gate(ans), [])
        # LLM 改写了标题行 → 无法确定型号 → 跳过，不臆测
        self.assertEqual(eh.cache_gate(_table(None, "Singapore · International | $1.5 | — | $4.5 | — | —")), [])

    def test_untitled_table_uses_question_model(self):
        """2026-12-03 基线实测：LLM 不抄型号标题行，事故原题的表无标题——
        必须能从问题文本定型号，否则硬门对事故原题失效"""
        ans = _HEAD + "\n| Singapore · International | $1.5 | — | $4.5 | — | — |\n"
        self.assertEqual(eh.cache_gate(ans, "qwen4-max 的输入价格"),
                         ["qwen4-max@Singapore 缓存输入价为占位符"])
        # 地域以行标签为准：问题问北京、表却写 Singapore 且缓存列留 — → 仍判违规
        self.assertEqual(eh.cache_gate(ans, "Qwen4 Max 北京的价格是多少"),
                         ["qwen4-max@Singapore 缓存输入价为占位符"])
        self.assertEqual(eh.cache_gate(ans, "wan3.0 并发是多少"), [])        # 问题型号不在 oracle → 不臆测
        self.assertEqual(eh.cache_gate(ans), [])                              # 没给问题 → 不臆测

    def test_untitled_table_with_multiple_models_is_skipped(self):
        """问题命中多个型号时，无标题的表无法归属到型号 → 跳过"""
        ans = _HEAD + "\n| Singapore · International | $2 | — | $6 | — | — |\n"
        self.assertEqual(eh.cache_gate(ans, "qwen3.8-max 和 deepseek-v4.1-flash 哪个便宜"), [])

    def test_question_prefix_matches_longest_only(self):
        oracle = {"Singapore": {"qwen3.8-max": {}, "qwen3.8-max-0902": {}, "qwen4-max": {}}}
        self.assertEqual(eh._question_models("qwen3.8-max-0902 多少钱", oracle), {"qwen3.8-max-0902"})
        self.assertEqual(eh._question_models("qwen3.8-max 多少钱", oracle), {"qwen3.8-max"})
        self.assertEqual(eh._question_models("Qwen4 Max 价格", oracle), {"qwen4-max"})   # 大小写与空格归一
        self.assertEqual(eh._question_models("万3.0 并发多少", oracle), set())
        self.assertEqual(eh._question_models("", oracle), set())

    def test_oracle_unavailable_skips_gate(self):
        saved = eh._load_oracle
        eh._load_oracle = lambda: None
        try:
            ans = _table("qwen4-max", "Singapore · International | $1.5 | — | $4.5 | — | —")
            self.assertEqual(eh.cache_gate(ans, "qwen4-max 的输入价格"), [])
        finally:
            eh._load_oracle = saved

    def test_media_table_is_ignored(self):
        ans = ("**wan3.0-video · 模型详情页定价（按秒计费）**\n\n"
               "| 模型 (Model ID) | Region | 分辨率 | 单价 | 备注 |\n|---|---|---|---|---|\n"
               "| wan3.0-video | Singapore | 720P | $0.1 | — |")
        self.assertEqual(eh.cache_gate(ans), [])
        self.assertEqual(eh.region_gate(ans), [])

    def test_region_mislabel_is_caught(self):
        """2026-12-03 事故：美国节的表被挂到北京名下，行标签自相矛盾"""
        ans = _table("qwen4-max",
                     "China (Beijing) | $1.413 | $0.071 | $4.24 | $1.767 | $2.827 | —",
                     "China (Beijing) · Virginia | $1.5 | $0.075 | $4.5 | — | —")
        self.assertEqual(eh.region_gate(ans), ["地域标错: China (Beijing) · Virginia"])
        self.assertEqual(eh.cache_gate(ans), [])   # 缓存列都有值，地域错由 region_gate 抓

    def test_legit_beijing_scopes_pass(self):
        ans = _table("qwen4-max",
                     "China (Beijing) | $1.413 | $0.071 | $4.24 | — | —",
                     "China (Beijing) · Global | $1.413 | $0.071 | $4.24 | — | —",
                     "China (Beijing) · the Chinese mainland | $1.413 | $0.071 | $4.24 | — | —",
                     "China (Beijing) · busy hours | $1.272 | $0.127 | $3.816 | — | —")
        self.assertEqual(eh.region_gate(ans), [])

    def test_title_with_uppercase_name_is_not_a_model_title(self):
        """加粗正文（如 **Qwen4-Max · 旗舰**）不是证据表标题：其后的表型号为 None，硬门跳过"""
        ans = "**Qwen4-Max · 旗舰**\n" + _HEAD + "\n| Singapore · International | $1.5 | — | $4.5 | — | — |\n"
        tables = eh._price_tables(ans)
        self.assertEqual([m for m, _ in tables], [None])
        self.assertEqual(eh.cache_gate(ans), [])
        self.assertEqual(eh.region_gate(ans), [])


class JudgeQualityConcurrencyTest(unittest.TestCase):
    def test_judges_overlap_and_report_order_is_preserved(self):
        cases = [{"id": f"case-{i}", "q": f"q{i}", "focus": "mock"} for i in range(4)]
        active = 0
        max_active = 0
        lock = threading.Lock()

        def fake_ask(q):
            return {"answer": f"answer {q}", "error": "", "elapsed": 0.1,
                    "done": {"answer_id": q, "latency_ms": 100}}

        def fake_judge(_client, q, _answer, _hard):
            nonlocal active, max_active
            with lock:
                active += 1
                max_active = max(max_active, active)
            time.sleep(0.05)
            with lock:
                active -= 1
            return {"raw_ok": True, "elapsed": 0.05, "tokens": 1,
                    "scores": {k: 5 for k in ("structure", "caliber", "brevity", "usability")},
                    "verdict": "pass", "issues": [], "one_line": q}

        env = {"DASHSCOPE_API_KEY": "test", "DASHSCOPE_BASE_URL": "http://localhost",
               "EVAL_JUDGE_CONCURRENCY": "2", "EVAL_JUDGE_EFFORT": "low"}
        with tempfile.TemporaryDirectory() as td, patch.dict(os.environ, env), \
                patch.object(jq, "CASES", cases), patch.object(jq, "REPORT_DIR", Path(td)), \
                patch.object(jq, "ask", side_effect=fake_ask), \
                patch.object(jq, "judge", side_effect=fake_judge), \
                patch.object(jq.httpx, "get") as health, patch.object(jq, "OpenAI"), \
                patch.object(sys, "argv", ["judge_quality.py"]):
            health.return_value.raise_for_status.return_value = None
            with self.assertRaises(SystemExit) as exited:
                jq.main()
            report = next(Path(td).glob("quality-*.json"))
            payload = json.loads(report.read_text(encoding="utf-8"))

        self.assertEqual(exited.exception.code, 0)
        self.assertGreater(max_active, 1)
        self.assertLessEqual(max_active, 2)
        self.assertEqual([x["id"] for x in payload["results"]], [c["id"] for c in cases])
        self.assertEqual(payload["judge_effort"], "low")


class JudgeConcurrencyTest(unittest.TestCase):
    def test_default_is_four(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(eh.judge_concurrency(), 4)

    def test_eight_is_supported(self):
        with patch.dict(os.environ, {"EVAL_JUDGE_CONCURRENCY": "8"}):
            self.assertEqual(eh.judge_concurrency(), 8)

    def test_empty_uses_default(self):
        with patch.dict(os.environ, {"EVAL_JUDGE_CONCURRENCY": ""}):
            self.assertEqual(eh.judge_concurrency(), 4)

    def test_invalid_values_are_rejected(self):
        for raw in ("0", "-1", "abc"):
            with self.subTest(raw=raw), patch.dict(os.environ, {"EVAL_JUDGE_CONCURRENCY": raw}):
                with self.assertRaisesRegex(ValueError, "正整数"):
                    eh.judge_concurrency()


class JudgeEffortTest(unittest.TestCase):
    """评审思考强度开关：glm-5.3 不能关思考、thinking_budget 静默无效，
    只有 reasoning_effort 可用；默认 low（判定与长思考一致，单次耗时降一个量级）。"""

    def test_default_is_low(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(eh.judge_effort(), {"reasoning_effort": "low"})

    def test_empty_restores_model_default_thinking(self):
        for raw in ("", "   "):
            with self.subTest(raw=raw), patch.dict(os.environ, {"EVAL_JUDGE_EFFORT": raw}):
                self.assertIsNone(eh.judge_effort())

    def test_other_levels_pass_through_normalized(self):
        with patch.dict(os.environ, {"EVAL_JUDGE_EFFORT": " High "}):
            self.assertEqual(eh.judge_effort(), {"reasoning_effort": "high"})

    def test_both_judge_call_sites_send_the_same_setting(self):
        """eval_harness 的 run 与 judge_quality 必须用同一档评审，否则两处评分不可比"""
        sent = []

        class Completions:
            def create(self, **kw):
                sent.append(kw.get("extra_body"))
                msg = type("M", (), {"content": '{"scores": {"structure": 5, "caliber": 5, '
                                                '"brevity": 5, "usability": 5, "coverage": 5}, '
                                                '"verdict": "pass", "issues": [], "one_line": "ok"}'})
                return type("R", (), {"choices": [type("C", (), {"message": msg, "finish_reason": "stop"})()],
                                      "usage": type("U", (), {"total_tokens": 1})})

        client = type("Client", (), {"chat": type("Chat", (), {"completions": Completions()})})
        hard = {"has_table": False, "price_status": "", "kb_leak": []}
        for env in ("low", ""):
            with self.subTest(env=env), patch.dict(os.environ, {"EVAL_JUDGE_EFFORT": env}):
                sent.clear()
                eh._run_judge(client, {"question": "q", "must_contain": [], "must_avoid": []}, "a", hard)
                jq.judge(client, "q", "a", hard)
                self.assertEqual(sent[0], sent[1])
                self.assertEqual(sent[0], {"reasoning_effort": "low"} if env else None)

    def test_reports_record_effort_and_flag_tier_change(self):
        """报告要记下当轮评审档位：历史报告由长思考评出（无该字段），
        档位不同的对比须注明边界题可能翻转，免得把翻转当成架构回归"""
        results = [{"id": "qa-1", "type": "spec", "question": "q", "answer": "a",
                    "verdict": "pass", "latency_ms": 1000, "hard_fail": [],
                    "judge": {"scores": {"coverage": 5}, "verdict": "pass"}}]
        base = {"ts": "base", "accuracy": 100.0, "latency": {}, "results": []}
        args = type("Args", (), {"baseline": None, "save_baseline": False})()
        for env, name, changed in (("low", "low", True), ("", "default", False)):
            with self.subTest(env=env), tempfile.TemporaryDirectory() as td, \
                    patch.dict(os.environ, {"EVAL_JUDGE_EFFORT": env}), \
                    patch.object(eh, "REPORT_DIR", Path(td)), \
                    patch.object(eh, "BASELINE_PATH", Path(td) / "baseline.json"), \
                    patch.object(eh, "_latest_report", return_value=base):
                with self.assertRaises(SystemExit):
                    eh._report([dict(r) for r in results], {"meta": {}}, args)
                report = next(Path(td).glob("eval-*.json"))
                payload = json.loads(report.read_text(encoding="utf-8"))
                md = report.with_suffix(".md").read_text(encoding="utf-8")
            self.assertEqual(payload["judge_effort"], name)
            self.assertEqual(payload["comparison"]["judge_effort_changed"], changed)
            self.assertEqual(payload["comparison"]["base_judge_effort"], "default")
            self.assertIn(f"思考档位 {name}", md)
            self.assertEqual("边界题可能翻转" in md, changed)


class JudgeRawOkTest(unittest.TestCase):
    """run 的评审结果必须带 raw_ok：verdict_of 靠它区分「评审没有可用结果」。

    2026-12-04 修复前 _run_judge 原样返回 _llm_json 的输出（没有 raw_ok），所有 case
    都被判成 warn——11-12 至 12-04 的报告全部 pass=0，退化检测（pass→fail）从未触发。
    """

    HARD = {"has_table": False, "price_status": "", "kb_leak": []}
    CASE = {"question": "q", "must_contain": [], "must_avoid": []}
    FIVE = {k: 5 for k in ("coverage", "structure", "caliber", "brevity", "usability")}

    def _judge(self, out):
        with patch.object(eh, "_llm_json", return_value=out):
            return eh._run_judge(None, self.CASE, "a", self.HARD)

    def test_usable_judge_result_can_pass(self):
        for scores, expected in ((self.FIVE, "pass"), ({"coverage": 3}, "warn")):
            with self.subTest(scores=scores):
                jd = self._judge({"scores": scores, "verdict": "pass", "issues": [], "one_line": ""})
                self.assertTrue(jd["raw_ok"])
                self.assertEqual(jq.verdict_of(self.HARD, jd), expected)

    def test_unusable_judge_result_never_passes(self):
        """解析失败、verdict 不在档、没有分数：一律判 warn，续跑时重判"""
        for out in ({}, {"scores": self.FIVE, "verdict": "excellent"},
                    {"verdict": "pass"}, {"scores": [], "verdict": "pass"}):
            with self.subTest(out=out):
                jd = self._judge(out)
                self.assertFalse(jd["raw_ok"])
                self.assertEqual(jq.verdict_of(self.HARD, jd), "warn")

    def test_old_reports_are_rescored_when_compared(self):
        """旧报告（评审结果无 raw_ok）按现行规则重算后再比：不把 pass 记成 warn，也不必重跑"""
        hard = dict(self.HARD)
        old = [
            {"id": "a", "verdict": "warn", "hard_fail": [], "hard": hard,
             "judge": {"verdict": "pass", "scores": dict(self.FIVE)}},
            {"id": "b", "verdict": "warn", "hard_fail": [], "hard": hard,
             "judge": {"verdict": "pass", "scores": {"coverage": 3}}},
            {"id": "c", "verdict": "warn", "hard_fail": [], "hard": hard, "judge": {}},
            {"id": "d", "verdict": "fail", "hard_fail": ["x"], "hard": hard,
             "judge": {"verdict": "pass", "scores": dict(self.FIVE)}},
        ]
        self.assertEqual([eh._verdict_recorded(r) for r in old],
                         ["pass", "warn", "warn", "fail"])
        base = {"ts": "old", "accuracy": 0.0, "latency": {"avg": 10, "p95": 20}, "results": old}
        cur = {"accuracy": 25.0, "latency": {"avg": 10, "p95": 20}, "judge_effort": "default",
               "results": [
                   {**old[0], "verdict": "fail", "judge": {**old[0]["judge"], "verdict": "fail",
                                                                "raw_ok": True}},
                   {**old[1], "verdict": "pass"},
                   {**old[2], "verdict": "warn"},
                   {**old[3], "verdict": "warn", "hard_fail": []},
               ]}
        cmp = eh._compare(cur, base)
        self.assertEqual(cmp["acc_delta"], 0.0)          # 基线通过率按重算后的 25% 算
        self.assertEqual(cmp["regressions"], ["a"])   # pass→fail 且无硬门失败：judge 退化
        self.assertEqual(cmp["hard_regressions"], [])
        self.assertEqual(cmp["improvements"], ["d"])
        self.assertIn("judge 判定退化", cmp["verdict"])


if __name__ == "__main__":
    unittest.main()
