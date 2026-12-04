"""daily_audit 离线回归：不访问 ECS/OSS、不调评审模型。"""

import json
import sqlite3
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

import daily_audit as audit

# 轨迹三列上线前的 answers 表（部署前拉的旧快照即此结构）
_OLD_SCHEMA = """CREATE TABLE answers (
    id INTEGER, session_id TEXT, question TEXT, answer TEXT, sources_json TEXT,
    price_status TEXT, price_audit TEXT, llm_model TEXT, latency_ms INTEGER,
    interrupted INTEGER, created_at TEXT, feedback TEXT, feedback_reason TEXT)"""
_NEW_SCHEMA = """CREATE TABLE answers (
    id INTEGER, session_id TEXT, question TEXT, answer TEXT, sources_json TEXT,
    price_status TEXT, price_audit TEXT, llm_model TEXT, latency_ms INTEGER,
    interrupted INTEGER, created_at TEXT, feedback TEXT, feedback_reason TEXT,
    tool_trace_json TEXT, history_json TEXT, image_count INTEGER)"""


class DailyAuditTest(unittest.TestCase):
    def test_internal_sessions_are_excluded(self):
        self.assertTrue(audit.INTERNAL_SESSION_RE.match("judge-123"))
        self.assertTrue(audit.INTERNAL_SESSION_RE.match("diagnose-123"))
        self.assertFalse(audit.INTERNAL_SESSION_RE.match("browser-session-123"))

    def test_hard_failure_and_slow_signals(self):
        row = audit.inspect_row({
            "id": 1, "question": "价格", "answer": "见 knowledge/qwen.md",
            "sources_json": "[]", "price_status": "official",
            "price_audit": "mismatch:$1", "latency_ms": 120001,
            "interrupted": 0, "feedback": "down",
        })
        self.assertIn("price_mismatch", row["flags"])
        self.assertIn("internal_path_leak", row["flags"])
        self.assertIn("feedback_down", row["flags"])
        self.assertIn("slow_over_120s", row["flags"])
        self.assertEqual(audit._final_verdict(row), "fail")

    def test_unreviewed_is_not_pass(self):
        row = audit.inspect_row({
            "id": 2, "question": "你好", "answer": "你好，有什么可以帮你？",
            "sources_json": "[]", "price_status": "", "price_audit": "",
            "latency_ms": 100, "interrupted": 0, "feedback": None,
        })
        self.assertEqual(row["flags"], [])
        self.assertEqual(audit._final_verdict(row), "unreviewed")

    def test_recommendation_contains_impact_and_regression(self):
        row = {
            "id": 3, "verdict": "warn",
            "judge": {"category": "followup", "suggestion": "补充多轮上下文", "needs_replay": True},
        }
        rec = audit._recommendations([row])[0]
        self.assertEqual(rec["category"], "followup")
        self.assertIn("影响", rec["impact"])
        self.assertIn("test_followup.py", rec["regression"])
        self.assertTrue(rec["needs_replay"])

    def test_malformed_sources_do_not_break_audit(self):
        row = audit.inspect_row({
            "id": 4, "question": "价格", "answer": "回答",
            "sources_json": "not-json", "price_status": "official", "price_audit": "ok",
            "latency_ms": 1000, "interrupted": 0, "feedback": None,
        })
        self.assertEqual(row["source_count"], 0)
        self.assertIn("official_without_sources", row["flags"])

    def test_screenshot_totals_are_not_hard_fail_without_semantic_review(self):
        row = audit.inspect_row({
            "id": 5, "question": "多少钱（附 1 张截图）", "answer": "| 小计 |\n| $10 |",
            "sources_json": "[]", "price_status": "official", "price_audit": "mismatch:10",
            "latency_ms": 1000, "interrupted": 0, "feedback": None,
        })
        self.assertIn("derived_price_audit", row["flags"])
        self.assertNotIn("price_mismatch", row["flags"])
        self.assertEqual(audit._final_verdict(row), "warn")

    def test_later_explicit_correction_confirms_previous_failure(self):
        previous = {"id": 10, "session_id": "s", "answer": "错误合计", "flags": []}
        later = {"id": 11, "session_id": "s", "answer": "确实算错，上一轮误写为 10 倍", "flags": []}
        audit._mark_later_corrections([previous, later])
        self.assertIn("later_corrected_error", previous["flags"])
        self.assertEqual(previous["corrected_by"], 11)
        self.assertEqual(audit._final_verdict(previous), "fail")

    def test_failed_judge_ids_can_be_read_beyond_cursor(self):
        # 老快照：没有 tool_trace_json / history_json / image_count 三列，读取必须降级而非崩溃
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "qa.db"
            conn = sqlite3.connect(db)
            conn.execute(_OLD_SCHEMA)
            now = datetime.now().astimezone().isoformat(timespec="seconds")
            conn.execute("INSERT INTO answers VALUES (1,'s','q','a','[]','','','',1,0,?,'','')", (now,))
            conn.commit()
            conn.close()
            rows, _ = audit._read_rows(db, after_id=2, since_hours=24, include_ids=[1])
            self.assertEqual([x["id"] for x in rows], [1])
            self.assertFalse(rows[0]["trace_available"])
            self.assertEqual(rows[0]["trace"], [])
            self.assertEqual(rows[0]["history_source"], "")
            # 无轨迹时不拆耗时，也不把「未调工具」当成信号
            row = audit.inspect_row({**rows[0], "question": "今天多少钱（附 1 张截图）"})
            self.assertIsNone(row["non_tool_ms"])
            self.assertNotIn("cost_without_calculator", row["flags"])
            self.assertEqual(audit._tool_summary(row), "无轨迹（旧快照）")

    def test_trace_columns_are_read_and_history_prefers_stored_snapshot(self):
        now = datetime.now().astimezone().isoformat(timespec="seconds")
        trace = [{"name": "verify_price", "arguments": "{}", "status": "ok", "latency_ms": 1500},
                 {"name": "get_fx_rate", "arguments": "{}", "status": "error", "latency_ms": 500}]
        stored = [{"role": "user", "content": "看看多少钱"},
                  {"role": "assistant", "content": "表在这"}]
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "qa.db"
            conn = sqlite3.connect(db)
            conn.execute(_NEW_SCHEMA)
            conn.execute(
                "INSERT INTO answers VALUES (1,'s','早先一轮','早先回答','[]','','','',100,0,?,'','', ?, ?, 1)",
                (now, json.dumps(trace), json.dumps(stored)))
            conn.execute(
                "INSERT INTO answers VALUES (2,'s','首轮','回答','[]','','','',100,0,?,'','', ?, '[]', 0)",
                (now, json.dumps(trace)))
            conn.commit()
            conn.close()
            rows, _ = audit._read_rows(db, after_id=0, since_hours=24)
        self.assertEqual([x["id"] for x in rows], [1, 2])
        first, second = rows
        self.assertTrue(first["trace_available"])
        self.assertEqual([t["name"] for t in first["trace"]], ["verify_price", "get_fx_rate"])
        # 落库快照优先于同会话反推：它才是本轮真正喂给模型的历史
        self.assertEqual(first["history_source"], "stored")
        self.assertEqual(first["history"], stored)
        self.assertEqual(first["image_count"], 1)
        self.assertEqual(second["history_source"], "reconstructed")
        self.assertEqual([h["id"] for h in second["history"]], [1])
        self.assertIn("Q: 早先一轮", audit._history_text(second["history"][0]))
        self.assertEqual(audit._history_text(stored[0]), "user: 看看多少钱")

    def test_tool_trace_drives_deterministic_signals_and_latency_split(self):
        base = {"id": 9, "session_id": "s", "answer": "回答", "sources_json": "[]",
                "price_status": "official", "price_audit": "ok", "latency_ms": 30000,
                "interrupted": 0, "feedback": None, "trace_available": True,
                "history_source": ""}
        cost_q = "这张用量截图总共多少钱（附 1 张截图）"
        # 工具报错：进入复核，但无语义证据时不算失败
        row = audit.inspect_row({**base, "question": "qwen4-max 价格",
                                 "trace": [{"name": "verify_price", "status": "error",
                                            "latency_ms": 1200}]})
        self.assertIn("tool_error", row["flags"])
        self.assertEqual(row["tool_ms"], 1200)
        self.assertEqual(row["non_tool_ms"], 28800)
        self.assertEqual(audit._final_verdict(row), "warn")
        self.assertEqual(audit._tool_summary(row), "verify_price 1.2s❌")
        # 成本题未调计算器：#198 模型心算事故的确定性证据
        bypass = audit.inspect_row({**base, "question": cost_q, "image_count": 1, "trace": []})
        self.assertIn("cost_without_calculator", bypass["flags"])
        self.assertEqual(audit._final_verdict(bypass), "warn")
        self.assertEqual(audit._tool_summary(bypass), "未调工具")
        # 走了计算器就不标
        ok = audit.inspect_row({
            **base, "question": cost_q, "image_count": 1,
            "trace": [{"name": "calculate_token_cost", "status": "ok", "latency_ms": 300}]})
        self.assertNotIn("cost_without_calculator", ok["flags"])
        # 识别带图：image_count 列优先，老快照退回问句里的落库标记
        self.assertFalse(audit._cost_intent({"question": "这张用量截图总共多少钱", "image_count": 0}))
        self.assertTrue(audit._has_image({"question": cost_q, "image_count": 0}))
        self.assertTrue(audit._has_image({"question": "看看多少钱", "image_count": 2}))

    def test_trace_stat_excludes_old_snapshot_rows(self):
        traced = {"trace_available": True, "tool_names": ["verify_price"], "tool_ms": 2000,
                  "non_tool_ms": 8000, "flags": ["cost_without_calculator"]}
        legacy = {"trace_available": False, "tool_names": [], "tool_ms": 0,
                  "non_tool_ms": None, "flags": []}
        stat = audit._trace_stat([traced, legacy])
        self.assertEqual(stat["available"], 1)
        self.assertEqual(stat["missing"], 1)
        self.assertEqual(stat["with_tools"], 1)
        self.assertEqual(stat["cost_without_calculator"], 1)
        self.assertEqual(stat["calls"], {"verify_price": 1})
        self.assertEqual(stat["tool_seconds_avg"], 2.0)
        self.assertEqual(stat["non_tool_seconds_avg"], 8.0)


if __name__ == "__main__":
    unittest.main()
