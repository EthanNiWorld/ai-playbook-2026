"""成片评测闭环的离线回归：不联网、不调付费 API、不跑 ffmpeg。

覆盖重点（按踩坑教训排序）：
  1. 正向路径必须可达：硬指标全绿 + 评审 pass 且分数达标 → 最终 pass
     （presale 2026-11-12~12-04 因 raw_ok 缺失导致 pass 恒 0，离线用例只覆盖失败路径没发现）
  2. 不可用输入必须落到 warn：评审解析失败 / 枚举外 verdict / 空 scores
  3. 硬门优先于 judge 结论；代码层已知瑕疵（hard warn）最多 warn
  4. build 只收目标视频模型产出（用户口径：只测 happywan-prime 产生的）
  5. 断点续跑：--resume 时已有结果的 case 不再调用硬指标/评审
  6. 与 pipeline 的台词/时长口径一致性（防两处实现漂移）
  7. 红灯自检：一条故意失败的断言必须能让套件变红

运行: .venv/bin/python eval-based-loop/test_eval_video.py
"""
import json
import os
import sys
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT.parent))

import requests  # noqa: E402

import config  # noqa: E402
import eval_harness as eh  # noqa: E402
import judge_video as jv  # noqa: E402

_ORIG_POST = requests.post
# 硬指标入口会先判文件存在，夹具统一用一个真实存在的路径（内容无关，全部探测已打桩）
FAKE_VIDEO = str(Path(__file__).resolve())


def setUpModule():
    """全局断网：任何真实 HTTP 调用直接报错，保证「离线」不是口头约定。"""
    def _boom(*a, **k):
        raise RuntimeError("离线套件禁止真实网络调用")
    requests.post = _boom


def tearDownModule():
    requests.post = _ORIG_POST


GOOD_SCORES = {"identity": 5, "realism": 4, "fluency": 5, "narrative": 4, "dialogue": 5}


def _case(**kw):
    c = {"case_id": "run_x#s1t0", "run": "run_x", "scene_id": 1, "take_id": 0,
         "video": "run_x/scene_1_take0.mp4", "refs": [], "model": "happywan-prime",
         "resolution": "720P", "ratio": "3:4", "audio_expected": True,
         "expected_duration": 21, "scene_prompt": "海关大厅", "dialogue_expected": "老板白饭一碗",
         "must_contain": [], "must_avoid": [], "focus": ""}
    c.update(kw)
    return c


def _spec(**kw):
    s = {"has_video": True, "has_audio": True, "width": 834, "height": 1112,
         "fps": 24.0, "vcodec": "h264", "duration": 21.0}
    s.update(kw)
    return s


def _scan(**kw):
    s = {"mean_volume_db": -18.0, "max_volume_db": -1.0,
         "black_seconds": 0.0, "freeze_seconds": 0.0}
    s.update(kw)
    return s


class OfflineGuardTest(unittest.TestCase):
    def test_network_is_blocked(self):
        with self.assertRaises(RuntimeError):
            requests.post("http://example.invalid", json={})


class RedLightSelfCheckTest(unittest.TestCase):
    def test_framework_can_go_red(self):
        """自检：故意失败的断言必须抛错，证明套件不是永久假绿。"""
        with self.assertRaises(AssertionError):
            self.assertEqual(1, 2, "这条断言故意失败")


class VerdictTest(unittest.TestCase):
    def test_positive_path_reaches_pass(self):
        """正向：硬指标全绿 + 评审 pass 且分数达标 → pass（防 pass 恒 0）。"""
        hard = {"hard_fail": [], "warn": []}
        jd = {"verdict": "pass", "scores": dict(GOOD_SCORES), "raw_ok": True}
        self.assertEqual(jv.verdict_of(hard, jd), "pass")

    def test_hard_fail_beats_judge_pass(self):
        hard = {"hard_fail": ["silent_audio"], "warn": []}
        jd = {"verdict": "pass", "scores": dict(GOOD_SCORES), "raw_ok": True}
        self.assertEqual(jv.verdict_of(hard, jd), "fail")

    def test_judge_fail(self):
        self.assertEqual(jv.verdict_of({"hard_fail": [], "warn": []},
                                       {"verdict": "fail", "scores": dict(GOOD_SCORES),
                                        "raw_ok": True}), "fail")

    def test_unusable_judge_is_warn_not_pass(self):
        for jd in ({}, {"verdict": "pass", "scores": {}, "raw_ok": False},
                   {"verdict": "maybe", "scores": dict(GOOD_SCORES), "raw_ok": False}):
            self.assertEqual(jv.verdict_of({"hard_fail": [], "warn": []}, jd), "warn")

    def test_judge_warn_and_weak_score(self):
        self.assertEqual(jv.verdict_of({"hard_fail": [], "warn": []},
                                       {"verdict": "warn", "scores": dict(GOOD_SCORES),
                                        "raw_ok": True}), "warn")
        weak = dict(GOOD_SCORES, realism=3)
        self.assertEqual(jv.verdict_of({"hard_fail": [], "warn": []},
                                       {"verdict": "pass", "scores": weak, "raw_ok": True}), "warn")

    def test_hard_warn_caps_at_warn(self):
        """代码层已知瑕疵（静帧/台词偏弱）不能算 pass。"""
        self.assertEqual(jv.verdict_of({"hard_fail": [], "warn": ["freeze_frames"]},
                                       {"verdict": "pass", "scores": dict(GOOD_SCORES),
                                        "raw_ok": True}), "warn")

    def test_null_score_not_counted_as_weak(self):
        jd = {"verdict": "pass", "raw_ok": True,
              "scores": dict(GOOD_SCORES, identity=None)}
        self.assertEqual(jv.verdict_of({"hard_fail": [], "warn": []}, jd), "pass")


class JudgeValidTest(unittest.TestCase):
    def test_valid_and_invalid(self):
        self.assertTrue(jv.judge_valid({"verdict": "pass", "scores": {"identity": 5}}))
        self.assertFalse(jv.judge_valid({"verdict": "ok", "scores": {"identity": 5}}))
        self.assertFalse(jv.judge_valid({"verdict": "pass", "scores": {}}))
        self.assertFalse(jv.judge_valid({"verdict": "pass"}))
        self.assertFalse(jv.judge_valid({}))

    def test_extract_json_tolerates_fences_and_prose(self):
        self.assertEqual(jv.extract_json('```json\n{"a":1}\n```'), {"a": 1})
        self.assertEqual(jv.extract_json('前言 {"a": 2} 后语'), {"a": 2})
        self.assertEqual(jv.extract_json("没有 JSON"), {})
        self.assertEqual(jv.extract_json('{"a": 1'), {})


class HardChecksTest(unittest.TestCase):
    def _run(self, case=None, spec=None, scan=None, heard="老板白饭一碗", audio=True):
        case = case or _case()
        with patch.object(jv, "probe_spec", return_value=spec or _spec()), \
             patch.object(jv, "scan_stream", return_value=scan or _scan()), \
             patch.object(jv, "_extract_audio", return_value="/tmp/x.mp3" if audio else None), \
             patch.object(jv, "asr_text", return_value=heard):
            return jv.hard_checks(case, FAKE_VIDEO)

    def test_clean_clip_has_no_flags(self):
        h = self._run()
        self.assertEqual(h["hard_fail"], [])
        self.assertEqual(h["warn"], [])
        self.assertTrue(h["aspect_ok"] and h["pixel_ok"] and h["fps_ok"])
        self.assertGreaterEqual(h["dialogue_sim"], 0.85)

    def test_missing_video(self):
        h = jv.hard_checks(_case(), "/tmp/definitely_missing_sdp.mp4")
        self.assertEqual(h["hard_fail"], ["missing_video"])

    def test_aspect_and_fps_are_hard(self):
        h = self._run(spec=_spec(width=1920, height=1080))
        self.assertIn("aspect_mismatch", h["hard_fail"])
        h = self._run(spec=_spec(fps=30.0))
        self.assertIn("fps_off", h["hard_fail"])

    def test_pixel_budget_off_is_warn_only(self):
        # 同画幅但像素量偏离档位 >8%：只提醒，不判失败（避免未验证档位当硬门）
        h = self._run(spec=_spec(width=1000, height=1333))
        self.assertIn("pixel_budget_off", h["warn"])
        self.assertEqual(h["hard_fail"], [])
        self.assertTrue(h["aspect_ok"])

    def test_unknown_pixel_budget_is_info_only(self):
        h = self._run(case=_case(resolution="2K"))
        self.assertEqual(h["pixel_budget"], "unknown")
        self.assertNotIn("pixel_budget_off", h["warn"])

    def test_audio_missing_and_silent(self):
        h = self._run(spec=_spec(has_audio=False), scan=_scan(mean_volume_db=None))
        self.assertIn("no_audio", h["hard_fail"])
        h = self._run(scan=_scan(mean_volume_db=-70.0))
        self.assertIn("silent_audio", h["hard_fail"])

    def test_black_and_freeze(self):
        self.assertIn("black_frames", self._run(scan=_scan(black_seconds=1.2))["hard_fail"])
        h = self._run(scan=_scan(freeze_seconds=3.0))
        self.assertIn("freeze_frames", h["warn"])
        self.assertEqual(h["hard_fail"], [])

    def test_duration(self):
        self.assertIn("duration_out_of_range",
                      self._run(spec=_spec(duration=1.5))["hard_fail"])
        h = self._run(spec=_spec(duration=18.0))
        self.assertIn("duration_short", h["warn"])
        self.assertEqual(h["hard_fail"], [])

    def test_dialogue_thresholds(self):
        self.assertIn("dialogue_missing", self._run(heard="完全不相干的一句话")["hard_fail"])
        h = self._run(heard="老板白饭")
        self.assertIn("dialogue_weak", h["warn"])
        self.assertNotIn("dialogue_missing", h["hard_fail"])

    def test_asr_failure_is_warn_not_fail(self):
        """ASR 不可用 ≠ 成片有问题：必须与「台词不符」区分开。"""
        h = self._run(heard="<ASR失败 HTTP 500: ...>")
        self.assertIn("asr_failed", h["warn"])
        self.assertEqual(h["hard_fail"], [])
        h = self._run(audio=False)
        self.assertIn("asr_failed", h["warn"])

    def test_no_asr_flag_skips_dialogue(self):
        with patch.object(jv, "probe_spec", return_value=_spec()), \
             patch.object(jv, "scan_stream", return_value=_scan()):
            h = jv.hard_checks(_case(), FAKE_VIDEO, with_asr=False)
        self.assertNotIn("dialogue_sim", h)
        self.assertEqual(h["hard_fail"], [])


class PipelineParityTest(unittest.TestCase):
    """judge_video 的台词/时长口径必须与 pipeline 一致（两处实现防漂移）。"""

    def test_lines_norm_duration_match_pipeline(self):
        import pipeline

        sc = {"id": 1,
              "scene_prompt": '镜头一：她走进海关，说：“老板，白饭一碗。”镜头二：他答："要的！"',
              "dialogue": "老板，白饭一碗。", "scene_duration": 21,
              "shots": [{"duration": 5}, {"duration": 6}]}

        class _Stub:
            def _log(self, *a):
                pass

        self.assertEqual(jv.oneshot_lines(sc),
                         pipeline.ShortDramaPipeline._scene_oneshot_lines(None, sc))
        for t in ("老板，白饭一碗——我这罐辣酱，是从重庆背过来的！", "a b，c。d"):
            self.assertEqual(jv.norm_for_asr(t),
                             pipeline.ShortDramaPipeline._norm_for_asr(t))
        for s in (sc, {"id": 2, "shots": [{"duration": 3}]}, {"id": 3, "scene_duration": 99},
                  {"id": 4}):
            self.assertEqual(jv.oneshot_duration(s),
                             pipeline.ShortDramaPipeline._scene_oneshot_duration(_Stub(), s))


class BuildTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.out = Path(self.tmp.name)
        self._patch = patch.object(config, "OUTPUT_DIR", str(self.out))
        self._patch.start()

    def tearDown(self):
        self._patch.stop()
        self.tmp.cleanup()

    def _mk_run(self, name, model, scenes=1):
        d = self.out / name
        d.mkdir(parents=True)
        board = {"title": "测试剧", "character_ref_prompt": "25岁女孩",
                 "scenes": [{"id": i + 1, "scene_prompt": '她说：“你好。”',
                             "dialogue": "你好。", "scene_duration": 21,
                             "shots": [{"duration": 5}]} for i in range(scenes)]}
        (d / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False), encoding="utf-8")
        ck = {"custom_images": ["custom_02.jpg", "custom_01.jpg"],
              "video_tasks": [{"scene_id": i + 1, "take_id": 0, "model": model,
                               "resolution": "720P"} for i in range(scenes)]}
        (d / "checkpoint.json").write_text(json.dumps(ck, ensure_ascii=False), encoding="utf-8")
        (d / "report.json").write_text(json.dumps({"models_used": [model]}), encoding="utf-8")
        for i in range(scenes):
            (d / f"scene_{i + 1}_take0.mp4").write_bytes(b"x")
        (d / "charref_generated.png").write_bytes(b"x")
        for n in ("custom_01.jpg", "custom_02.jpg"):
            (d / n).write_bytes(b"x")
        return d

    def test_only_target_model_collected(self):
        a = self._mk_run("run_a_20261209_000001", "happywan-prime")
        self._mk_run("run_b_20261209_000002", "wan3.0-video")
        cases = eh._collect_cases([a, self.out / "run_b_20261209_000002"])
        self.assertEqual([c["run"] for c in cases], ["run_a_20261209_000001"])
        self.assertEqual(cases[0]["case_id"], "run_a_20261209_000001#s1t0")
        self.assertEqual(cases[0]["expected_duration"], 21)
        self.assertEqual(cases[0]["dialogue_lines"], ["你好。"])

    def test_refs_order_anchor_then_custom(self):
        a = self._mk_run("run_a_20261209_000001", "happywan-prime")
        self.assertEqual(eh._refs_of(a, {"custom_images": ["custom_02.jpg", "custom_01.jpg"]}),
                         ["charref_generated.png", "custom_02.jpg", "custom_01.jpg"])

    def test_paths_are_relative_no_local_abs(self):
        a = self._mk_run("run_a_20261209_000001", "happywan-prime")
        c = eh._collect_cases([a])[0]
        self.assertFalse(c["video"].startswith("/"))
        self.assertTrue(all(not r.startswith("/") for r in c["refs"]))

    def test_fallback_to_report_models_used(self):
        d = self._mk_run("run_c_20261209_000003", "happywan-prime")
        (d / "checkpoint.json").write_text(json.dumps({}), encoding="utf-8")
        cases = eh._collect_cases([d])
        self.assertEqual(len(cases), 1)
        self.assertEqual(cases[0]["model"], "happywan-prime")


class CompareTest(unittest.TestCase):
    def _res(self, cid, verdict, hard_fail=(), jd=None):
        return {"id": cid, "verdict": verdict, "hard_fail": list(hard_fail),
                "hard": {"hard_fail": list(hard_fail), "warn": []},
                "judge": jd if jd is not None else {"verdict": verdict, "raw_ok": True,
                                                    "scores": dict(GOOD_SCORES)}}

    def _sum(self, results):
        return {"accuracy": 0.0, "judge_thinking": "off",
                "latency": {"avg": 10, "p95": 20}, "results": results}

    def test_hard_regression_veto(self):
        base = self._sum([self._res("a", "pass")])
        cur = self._sum([self._res("a", "fail", hard_fail=["silent_audio"])])
        cmp = eh._compare(cur, base)
        self.assertEqual(cmp["hard_regressions"], ["a"])
        self.assertIn("硬门退化", cmp["verdict"])

    def test_judge_regression_is_noise(self):
        base = self._sum([self._res("a", "pass")])
        cur = self._sum([self._res("a", "fail")])
        cmp = eh._compare(cur, base)
        self.assertEqual(cmp["regressions"], ["a"])
        self.assertEqual(cmp["hard_regressions"], [])
        self.assertIn("judge 判定退化", cmp["verdict"])

    def test_improvement(self):
        base = self._sum([self._res("a", "warn"), self._res("b", "pass")])
        cur = self._sum([self._res("a", "pass"), self._res("b", "pass")])
        cmp = eh._compare(cur, base)
        self.assertEqual(cmp["improvements"], ["a"])
        self.assertIn("改进", cmp["verdict"])

    def test_flat_with_slower_p95(self):
        base = self._sum([self._res("a", "pass")])
        cur = self._sum([self._res("a", "pass")])
        cur["latency"] = {"avg": 30, "p95": 40}
        self.assertIn("耗时上升", eh._compare(cur, base)["verdict"])

    def test_no_base(self):
        self.assertEqual(eh._compare(self._sum([]), None), {"has_base": False})

    def test_verdict_recorded_recomputes_old_reports(self):
        """旧记录没有 raw_ok：按现行规则重算，不改旧文件。"""
        old_pass = {"id": "a", "verdict": "warn", "hard_fail": [], "hard": {"hard_fail": [], "warn": []},
                    "judge": {"verdict": "pass", "scores": dict(GOOD_SCORES)}}
        self.assertEqual(eh._verdict_recorded(old_pass), "pass")
        hard = {"id": "b", "verdict": "fail", "hard_fail": ["x"],
                "hard": {"hard_fail": ["x"], "warn": []}, "judge": {}}
        self.assertEqual(eh._verdict_recorded(hard), "fail")
        new = {"id": "c", "verdict": "warn", "hard_fail": [], "hard": {"hard_fail": [], "warn": []},
               "judge": {"verdict": "pass", "raw_ok": False, "scores": dict(GOOD_SCORES)}}
        self.assertEqual(eh._verdict_recorded(new), "warn")


class RunFlowTest(unittest.TestCase):
    """cmd_run 端到端（全部打桩）：正向 pass、续跑跳过、报告产出。"""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        (self.base / "out").mkdir()
        for n in ("run_x", "run_y"):
            d = self.base / "out" / n
            d.mkdir()
            (d / "scene_1_take0.mp4").write_bytes(b"x")
        self.cases = [_case(case_id=f"{n}#s1t0", run=n, video=f"{n}/scene_1_take0.mp4")
                      for n in ("run_x", "run_y")]
        self._patches = [
            patch.object(config, "OUTPUT_DIR", str(self.base / "out")),
            patch.object(eh, "GOLDEN_PATH", self.base / "golden.json"),
            patch.object(eh, "PARTIAL_PATH", self.base / "partial.json"),
            patch.object(eh, "BASELINE_PATH", self.base / "baseline.json"),
            patch.object(eh, "REPORT_DIR", self.base / "reports"),
        ]
        for p in self._patches:
            p.start()
        eh._atomic_write(eh.GOLDEN_PATH, {"ts": "t", "video_model": "happywan-prime",
                                          "cases": self.cases})

    def tearDown(self):
        for p in self._patches:
            p.stop()
        self.tmp.cleanup()

    def _args(self, **kw):
        a = Namespace(cmd="run", ids=None, limit=None, resume=False, no_judge=False,
                      no_asr=True, save_baseline=False, baseline=None)
        for k, v in kw.items():
            setattr(a, k, v)
        return a

    def test_run_all_pass_and_report_written(self):
        calls = {"hard": 0, "judge": 0}

        def fake_hard(case, video, with_asr=True):
            calls["hard"] += 1
            return {"hard_fail": [], "warn": [], "width": 834, "height": 1112, "fps": 24.0}

        def fake_judge(case, video, hard, client=None):
            calls["judge"] += 1
            return {"verdict": "pass", "scores": dict(GOOD_SCORES), "raw_ok": True,
                    "issues": ["00:07 轻微瑕疵"], "one_line": "可用"}

        with patch.object(jv, "hard_checks", fake_hard), patch.object(jv, "judge", fake_judge):
            eh.cmd_run(self._args(save_baseline=True))
        self.assertEqual((calls["hard"], calls["judge"]), (2, 2))
        reports = list((self.base / "reports").glob("video-eval-*.md"))
        self.assertEqual(len(reports), 1)
        text = reports[0].read_text(encoding="utf-8")
        self.assertIn("通过率 **100.0%**", text)
        self.assertIn("run_x#s1t0", text)
        self.assertTrue(eh.BASELINE_PATH.is_file())
        saved = json.loads(eh.PARTIAL_PATH.read_text(encoding="utf-8"))
        self.assertEqual(saved["run_x#s1t0"]["verdict"], "pass")

    def test_resume_skips_completed(self):
        calls = {"hard": 0, "judge": 0}

        def fake_hard(case, video, with_asr=True):
            calls["hard"] += 1
            return {"hard_fail": [], "warn": []}

        def fake_judge(case, video, hard, client=None):
            calls["judge"] += 1
            return {"verdict": "pass", "scores": dict(GOOD_SCORES), "raw_ok": True}

        with patch.object(jv, "hard_checks", fake_hard), patch.object(jv, "judge", fake_judge):
            eh.cmd_run(self._args())
            self.assertEqual((calls["hard"], calls["judge"]), (2, 2))
            eh.cmd_run(self._args(resume=True))
        self.assertEqual((calls["hard"], calls["judge"]), (2, 2), "续跑不应重复调用")

    def test_hard_fail_exits_nonzero(self):
        def fake_hard(case, video, with_asr=True):
            return {"hard_fail": ["silent_audio"], "warn": []}

        with patch.object(jv, "hard_checks", fake_hard), \
             patch.object(jv, "judge", lambda *a, **k: {"verdict": "pass", "raw_ok": True,
                                                        "scores": dict(GOOD_SCORES)}):
            with self.assertRaises(SystemExit) as cm:
                eh.cmd_run(self._args())
        self.assertEqual(cm.exception.code, 1)

    def test_judge_exception_does_not_look_like_pass(self):
        def boom(*a, **k):
            raise RuntimeError("评审服务挂了")

        with patch.object(jv, "hard_checks", lambda *a, **k: {"hard_fail": [], "warn": []}), \
             patch.object(jv, "judge", boom):
            eh.cmd_run(self._args())   # 全部 warn，不该 exit(1)，但绝不能算 pass
        rec = json.loads(eh.PARTIAL_PATH.read_text(encoding="utf-8"))["run_x#s1t0"]
        self.assertFalse(rec["judge"]["raw_ok"])
        self.assertEqual(rec["verdict"], "warn")

    def test_no_judge_mode_uses_hard_only(self):
        with patch.object(jv, "hard_checks", lambda *a, **k: {"hard_fail": [], "warn": ["freeze_frames"]}):
            eh.cmd_run(self._args(no_judge=True))
        rec = json.loads(eh.PARTIAL_PATH.read_text(encoding="utf-8"))["run_x#s1t0"]
        self.assertIsNone(rec["judge"])
        self.assertEqual(rec["verdict"], "warn")

    def test_missing_refs_caps_verdict_at_warn(self):
        """评测集配了参考图但文件缺失 → 即使评审全 5 分也不能算 pass。"""
        def fake_hard(case, video, with_asr=True):
            return {"hard_fail": [], "warn": []}

        def fake_judge(case, video, hard, client=None):
            return {"verdict": "pass", "scores": dict(GOOD_SCORES), "raw_ok": True,
                    "missing_refs": ["run_x/charref_generated.png"], "n_refs": 0}

        with patch.object(jv, "hard_checks", fake_hard), patch.object(jv, "judge", fake_judge):
            eh.cmd_run(self._args())
        rec = json.loads(eh.PARTIAL_PATH.read_text(encoding="utf-8"))["run_x#s1t0"]
        self.assertIn("refs_missing", rec["hard_warn"])
        self.assertEqual(rec["verdict"], "warn")


class SummarizeTest(unittest.TestCase):
    def test_null_dims_counted_not_averaged(self):
        """null 维度不得进均分，但必须进未验证清单（防「恒 null」被当成没问题）。"""
        res = [{"id": "a", "verdict": "warn", "hard_fail": [], "hard_warn": [],
                "hard": {"hard_fail": [], "warn": []}, "hard_s": 1.0, "judge_s": 2.0,
                "judge": {"verdict": "warn", "raw_ok": True,
                          "scores": dict(GOOD_SCORES, dialogue=None)}}]
        s = eh._summarize(res, {"video_model": "happywan-prime"},
                          Namespace(no_judge=False))
        self.assertNotIn("dialogue", s["dims"])
        self.assertEqual(s["null_dims"], {"dialogue": 1})
        self.assertEqual(s["dims"]["identity"]["avg"], 5.0)


class JudgeCallTest(unittest.TestCase):
    """judge() 的接线：解析成功 → raw_ok True；解析失败 → raw_ok False（不是 pass）。"""

    def setUp(self):
        self.case = _case()
        self.hard = {"hard_fail": [], "warn": [], "width": 834, "height": 1112, "fps": 24.0}

    def _judge(self, reply):
        class _Client:
            def chat(self, messages, **kw):
                return reply
        with patch.object(jv, "prepare_video", return_value=__file__), \
             patch.object(jv.Qwen4MaxClient, "_encode_image", return_value=("b64", "image/jpeg")):
            return jv.judge(self.case, __file__, self.hard, client=_Client())

    def test_valid_reply(self):
        jd = self._judge(json.dumps({"scores": GOOD_SCORES, "verdict": "pass",
                                     "issues": [], "one_line": "好"}))
        self.assertTrue(jd["raw_ok"])
        self.assertEqual(jv.verdict_of(self.hard, jd), "pass")

    def test_unparsable_reply_is_warn(self):
        jd = self._judge("抱歉，我无法评审这段视频。")
        self.assertFalse(jd["raw_ok"])
        self.assertEqual(jv.verdict_of(self.hard, jd), "warn")

    def test_prompt_carries_anchor_and_meta(self):
        p = jv.build_prompt(_case(must_contain=["辣酱罐"], must_avoid=["手指畸变"],
                                  focus="看口型"), self.hard, n_refs=1)
        self.assertIn("辣酱罐", p)
        self.assertIn("手指畸变", p)
        self.assertIn("看口型", p)
        self.assertIn("system_meta", p)
        self.assertIn("图1", p)
        self.assertIn("不要用你自己的记忆", p)
        self.assertIn("听不到音轨", p)

    def test_prompt_without_refs_tells_identity_null(self):
        p = jv.build_prompt(_case(), self.hard, n_refs=0)
        self.assertIn("identity 维度无法对照", p)

    def test_relative_refs_are_resolved_and_attached(self):
        """回归：相对路径参考图必须解析到 OUTPUT_DIR，否则静默不传 → identity 恒 null。"""
        with tempfile.TemporaryDirectory() as td:
            (Path(td) / "ref.png").write_bytes(b"x")
            case = _case(refs=["ref.png"])
            seen = {}

            class _Client:
                def chat(self, messages, **kw):
                    seen["content"] = messages[0]["content"]
                    return json.dumps({"scores": GOOD_SCORES, "verdict": "pass",
                                       "issues": [], "one_line": "好"})

            with patch.object(config, "OUTPUT_DIR", td), \
                 patch.object(jv, "prepare_video", return_value=__file__), \
                 patch.object(jv.Qwen4MaxClient, "_encode_image", return_value=("b64", "image/jpeg")):
                jd = jv.judge(case, "clip.mp4", self.hard, client=_Client())
            self.assertEqual(jd["n_refs"], 1)
            self.assertEqual(jd["missing_refs"], [])
            self.assertEqual(sum(1 for c in seen["content"] if c["type"] == "image_url"), 1)

    def test_missing_refs_reported_not_silently_dropped(self):
        with tempfile.TemporaryDirectory() as td:
            class _Client:
                def chat(self, messages, **kw):
                    return json.dumps({"scores": GOOD_SCORES, "verdict": "pass",
                                       "issues": [], "one_line": "好"})

            with patch.object(config, "OUTPUT_DIR", td), \
                 patch.object(jv, "prepare_video", return_value=__file__):
                jd = jv.judge(_case(refs=["nope.png"]), "clip.mp4", self.hard, client=_Client())
            self.assertEqual(jd["n_refs"], 0)
            self.assertEqual(jd["missing_refs"], ["nope.png"])

    def test_resolve_keeps_absolute_paths(self):
        self.assertEqual(jv.resolve("/abs/a.mp4"), "/abs/a.mp4")
        self.assertTrue(jv.resolve("run_x/a.mp4").endswith(os.path.join("run_x", "a.mp4")))


class ChecksTest(unittest.TestCase):
    """清单核对通道：逐条判定、命中档位、未回答可见性。"""

    def _c(self, **kw):
        return _case(must_contain=["辣酱罐上桌"], must_avoid=["手指畸变多指"], **kw)

    def test_normalize_splits_by_kind_and_result(self):
        jd = {"checks": [{"item": "辣酱罐上桌", "kind": "contain", "result": "yes", "at": "00:03"},
                         {"item": "手指畸变多指", "kind": "avoid", "result": "no", "at": ""}]}
        chk = jv.normalize_checks(jd, self._c())
        self.assertEqual((chk["answered"], chk["expected"]), (2, 2))
        self.assertEqual([x["item"] for x in chk["contain_yes"]], ["辣酱罐上桌"])
        self.assertEqual(len(chk["avoid_miss"]), 1)
        self.assertEqual(chk["avoid_hit"], [])

    def test_avoid_hit_keeps_timestamp(self):
        jd = {"checks": [{"item": "手指畸变多指", "kind": "avoid",
                          "result": "yes", "at": "00:07"}]}
        self.assertEqual(jv.normalize_checks(jd, self._c())["avoid_hit"][0]["at"], "00:07")

    def test_malformed_checks_dropped_not_guessed(self):
        """枚举外/缺字段一律丢弃，不能猜成「未命中」。"""
        jd = {"checks": ["字符串", {"kind": "avoid"},
                         {"item": "x", "kind": "weird", "result": "yes"},
                         {"item": "y", "kind": "avoid", "result": "maybe"}]}
        chk = jv.normalize_checks(jd, self._c())
        self.assertEqual(chk["answered"], 0)
        self.assertEqual(len(chk["unknown"]), 4)

    def test_missing_checks_is_detectable(self):
        """清单存在但评审没给 checks → answered < expected，必须能被发现。"""
        chk = jv.normalize_checks({"scores": {}, "verdict": "pass"}, self._c())
        self.assertEqual((chk["answered"], chk["expected"]), (0, 2))

    def test_na_separate_from_no(self):
        jd = {"checks": [{"item": "辣酱罐上桌", "kind": "contain", "result": "na"}]}
        chk = jv.normalize_checks(jd, self._c())
        self.assertEqual(len(chk["na"]), 1)
        self.assertEqual(chk["contain_no"], [])

    def test_avoid_hit_downgrades_pass_to_warn(self):
        jd = {"verdict": "pass", "scores": dict(GOOD_SCORES), "raw_ok": True,
              "checks": [{"item": "手指畸变多指", "kind": "avoid",
                          "result": "yes", "at": "00:07"}]}
        self.assertEqual(jv.verdict_of({"hard_fail": [], "warn": []}, jd, self._c()), "warn")

    def test_avoid_hit_policy_can_escalate_to_fail(self):
        jd = {"verdict": "pass", "scores": dict(GOOD_SCORES), "raw_ok": True,
              "checks": [{"item": "手指畸变多指", "kind": "avoid", "result": "yes"}]}
        with patch.dict(os.environ, {"EVAL_AVOID_HIT": "fail"}):
            self.assertEqual(jv.verdict_of({"hard_fail": [], "warn": []}, jd, self._c()),
                             "fail")

    def test_avoid_miss_keeps_pass(self):
        """正向：清单全部未命中 + 评审 pass → 仍 pass（防通道把 pass 恒压成 warn）。"""
        jd = {"verdict": "pass", "scores": dict(GOOD_SCORES), "raw_ok": True,
              "checks": [{"item": "辣酱罐上桌", "kind": "contain", "result": "yes"},
                         {"item": "手指畸变多指", "kind": "avoid", "result": "no"}]}
        self.assertEqual(jv.verdict_of({"hard_fail": [], "warn": []}, jd, self._c()), "pass")

    def test_no_case_keeps_legacy_verdict(self):
        """老报告没有清单 → 不走通道（否则旧基线会被重算成别的档）。"""
        jd = {"verdict": "pass", "scores": dict(GOOD_SCORES), "raw_ok": True,
              "checks": [{"item": "x", "kind": "avoid", "result": "yes"}]}
        self.assertEqual(jv.verdict_of({"hard_fail": [], "warn": []}, jd), "pass")

    def test_hard_fail_still_beats_avoid_channel(self):
        jd = {"verdict": "pass", "scores": dict(GOOD_SCORES), "raw_ok": True,
              "checks": [{"item": "手指畸变多指", "kind": "avoid", "result": "yes"}]}
        self.assertEqual(jv.verdict_of({"hard_fail": ["silent_audio"], "warn": []},
                                       jd, self._c()), "fail")


class ShotCountTest(unittest.TestCase):
    """镜头数：只作信息项，阈值未标定前不得进硬门/提醒。"""

    def _hard(self, case, shots=None):
        ctx = [patch.object(jv, "probe_spec", return_value=_spec()),
               patch.object(jv, "scan_stream", return_value=_scan()),
               patch.object(jv, "_extract_audio", return_value="/tmp/x.mp3"),
               patch.object(jv, "asr_text", return_value="老板白饭一碗")]
        if shots is not None:
            ctx.append(patch.object(jv, "count_shots", return_value=shots))
        from contextlib import ExitStack
        with ExitStack() as st:
            for c in ctx:
                st.enter_context(c)
            return jv.hard_checks(case, FAKE_VIDEO)

    def test_count_shots_is_cuts_plus_one(self):
        class _R:
            returncode = 0
            stderr = "pts_time:1.5\npts_time:8.2\n"
        with patch.object(jv.subprocess, "run", return_value=_R()):
            self.assertEqual(jv.count_shots("/x.mp4"), 3)

    def test_count_shots_returns_none_on_failure(self):
        class _R:
            returncode = 1
            stderr = ""
        with patch.object(jv.subprocess, "run", return_value=_R()):
            self.assertIsNone(jv.count_shots("/x.mp4"))

    def test_mismatch_is_info_only(self):
        h = self._hard(_case(expected_shots=4), shots=3)
        self.assertEqual((h["shots_expected"], h["shots_detected"]), (4, 3))
        self.assertFalse(h["shots_ok"])
        self.assertEqual(h["hard_fail"], [])
        self.assertEqual(h["warn"], [])

    def test_no_expected_shots_skips_detection(self):
        """无 expected_shots 时不探测：离线夹具不得触发真实 ffmpeg。"""
        with patch.object(jv, "probe_spec", return_value=_spec()), \
             patch.object(jv, "scan_stream", return_value=_scan()), \
             patch.object(jv, "count_shots", side_effect=AssertionError("不该被调用")), \
             patch.object(jv, "_extract_audio", return_value="/tmp/x.mp3"), \
             patch.object(jv, "asr_text", return_value="老板白饭一碗"):
            h = jv.hard_checks(_case(), FAKE_VIDEO)
        self.assertNotIn("shots_detected", h)


class RubricVersionTest(unittest.TestCase):
    """判据版本变更必须拦截跨口径对比。"""

    def _sum(self, ver, results=None):
        return {"accuracy": 0.0, "judge_thinking": "off", "rubric_version": ver,
                "latency": {"avg": 10, "p95": 20}, "results": results or []}

    def _res(self, verdict):
        return {"id": "a", "verdict": verdict, "hard_fail": [],
                "hard": {"hard_fail": [], "warn": []},
                "judge": {"verdict": verdict, "raw_ok": True, "scores": dict(GOOD_SCORES)}}

    def test_version_change_blocks_comparison(self):
        cmp = eh._compare(self._sum("2", [self._res("pass")]),
                          self._sum("1", [self._res("pass")]))
        self.assertTrue(cmp["rubric_version_changed"])
        self.assertIn("判据版本变更", cmp["verdict"])

    def test_same_version_keeps_normal_verdict(self):
        cmp = eh._compare(self._sum("2", [self._res("pass")]),
                          self._sum("2", [self._res("pass")]))
        self.assertFalse(cmp["rubric_version_changed"])

    def test_legacy_baseline_without_version_is_incomparable(self):
        """旧基线没 rubric_version 字段 → 视为未知，必须判不可比而非静默通过。"""
        base = {"accuracy": 0.0, "judge_thinking": "off",
                "latency": {"avg": 10, "p95": 20}, "results": [self._res("pass")]}
        cmp = eh._compare(self._sum("2", [self._res("pass")]), base)
        self.assertTrue(cmp["rubric_version_changed"])


class DraftCasesTest(unittest.TestCase):
    """--from-draft：探测产物映射成 case，且不写 golden.json。"""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.out = Path(self.tmp.name) / "out"
        self.dir = self.out / "probe_oneshot_scene"
        self.dir.mkdir(parents=True)
        self._patch = patch.object(config, "OUTPUT_DIR", str(self.out))
        self._patch.start()
        self.draft = self.dir / "draft.json"
        self.draft.write_text(json.dumps({
            "resolution": "720P", "duration": 33, "ratio": "3:4",
            "lines": ["第一句。", "第二句！"],
            "images": [{"src": "a.jpg", "vf": "scale=1280:-2"},
                       {"src": "b.jpg", "vf": "crop=600:720:0:0"}],
            "prompt": "镜头1（近景推远）……镜头2（近景）……镜头3（远景）……镜头4（近景）",
        }, ensure_ascii=False), encoding="utf-8")
        (self.dir / "film_a.mp4").write_bytes(b"x")
        (self.dir / "film_b.mp4").write_bytes(b"x")

    def tearDown(self):
        self._patch.stop()
        self.tmp.cleanup()

    def test_maps_lines_prompt_shots_and_refs(self):
        cases = eh._cases_from_draft(self.draft, [str(self.dir / "film_a.mp4")])
        self.assertEqual(len(cases), 1)
        c = cases[0]
        self.assertEqual(c["case_id"], "probe_film_a")
        self.assertEqual(c["dialogue_expected"], "第一句。第二句！")
        self.assertEqual(c["expected_duration"], 33)
        self.assertEqual(c["expected_shots"], 4)
        self.assertEqual(c["refs"], ["probe_oneshot_scene/ref1.jpg",
                                     "probe_oneshot_scene/ref2.jpg"])
        self.assertFalse(c["video"].startswith("/"))

    def test_refs_override_for_control_experiment(self):
        """同一张锚定图配不同版本成片：refs 显式覆盖。"""
        self.draft.write_text(json.dumps({
            "resolution": "480P", "duration": 24, "ratio": "3:4",
            "lines": ["第一句。"], "refs": ["ref2.jpg"],
            "prompt": "镜头1……镜头2……镜头3……"}, ensure_ascii=False), encoding="utf-8")
        c = eh._cases_from_draft(self.draft, [str(self.dir / "film_b.mp4")])[0]
        self.assertEqual(c["refs"], ["probe_oneshot_scene/ref2.jpg"])
        self.assertEqual(c["expected_shots"], 3)

    def test_missing_video_is_skipped(self):
        self.assertEqual(eh._cases_from_draft(self.draft, [str(self.dir / "nope.mp4")]), [])

    def test_draft_cases_carry_anchor_error(self):
        """draft 模式没有 LLM 清单 → 必须显式标记，不能伪装成「核对通过」。"""
        c = eh._cases_from_draft(self.draft, [str(self.dir / "film_a.mp4")])[0]
        self.assertTrue(c.get("anchor_error"))

    def test_handwritten_checklist_clears_anchor_error(self):
        """draft 手写清单时不再标提炼失败，且清单真的进 case。"""
        self.draft.write_text(json.dumps({
            "resolution": "480P", "duration": 24, "ratio": "3:4",
            "lines": ["第一句。"], "refs": ["ref2.jpg"],
            "must_contain": ["男主角举杯"], "must_avoid": ["面部漂移变脸"],
            "focus": "看主角面部",
            "prompt": "镜头1……镜头2……"}, ensure_ascii=False), encoding="utf-8")
        c = eh._cases_from_draft(self.draft, [str(self.dir / "film_a.mp4")])[0]
        self.assertEqual(c["anchor_error"], "")
        self.assertEqual(c["must_avoid"], ["面部漂移变脸"])
        self.assertEqual(c["focus"], "看主角面部")


class SummarizeChecksTest(unittest.TestCase):
    def test_unanswered_and_no_checklist_are_separated(self):
        c1 = _case(case_id="a#s1t0", must_contain=["辣酱罐"], must_avoid=["手指畸变"])
        c2 = _case(case_id="b#s1t0")
        res = [
            {"id": "a#s1t0", "verdict": "warn", "hard_fail": [], "hard_warn": [],
             "hard": {"hard_fail": [], "warn": []}, "hard_s": 1.0, "judge_s": 2.0,
             "judge": {"verdict": "pass", "raw_ok": True, "scores": dict(GOOD_SCORES),
                       "checks": [{"item": "手指畸变", "kind": "avoid",
                                   "result": "yes", "at": "00:07"}]}},
            {"id": "b#s1t0", "verdict": "pass", "hard_fail": [], "hard_warn": [],
             "hard": {"hard_fail": [], "warn": []}, "hard_s": 1.0, "judge_s": 2.0,
             "judge": {"verdict": "pass", "raw_ok": True, "scores": dict(GOOD_SCORES)}},
        ]
        s = eh._summarize(res, {"video_model": "happywan-prime", "cases": [c1, c2]},
                          Namespace(no_judge=False))
        self.assertEqual(s["checks"]["avoid_hit_total"], 1)
        self.assertEqual(s["checks"]["unanswered"], ["a#s1t0"])    # 只答了 1/2
        self.assertEqual(s["checks"]["no_checklist"], ["b#s1t0"])
        self.assertEqual(s["rubric_version"], jv.RUBRIC_VERSION)


class ReportSectionsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self._patch = patch.object(eh, "REPORT_DIR", Path(self.tmp.name))
        self._patch.start()

    def tearDown(self):
        self._patch.stop()
        self.tmp.cleanup()

    def test_checks_and_shots_sections_rendered(self):
        summary = {
            "ts": "t", "n": 1, "accuracy": 0.0, "verdicts": {"warn": 1},
            "dims": {}, "null_dims": {}, "hard_fail_top": {}, "hard_warn_top": {},
            "latency": {"avg": 1, "p95": 1, "max": 1, "n": 1},
            "hard_latency": {"avg": 1, "p95": 1, "max": 1, "n": 1},
            "video_model": "happywan-prime", "judge_model": "qwen4-max",
            "rubric_version": jv.RUBRIC_VERSION, "judge_thinking": "off",
            "judge_concurrency": 3, "judge_skipped": False, "avoid_hit_policy": "warn",
            "checks": {"per_case": [{"id": "a",
                                     "avoid_hit": [{"item": "手指畸变", "at": "00:07"}],
                                     "contain_no": [], "answered": 1, "expected": 2}],
                       "avoid_hit_total": 1, "contain_no_total": 0,
                       "unanswered": ["a"], "no_checklist": [], "anchor_failed": []},
            "issues": [], "compare": {"has_base": False},
            "results": [{"id": "a", "verdict": "warn", "hard_fail": [], "hard_warn": [],
                         "hard": {"shots_expected": 4, "shots_detected": 3},
                         "judge": {"scores": dict(GOOD_SCORES), "one_line": "x"}}],
        }
        eh._report(summary, Namespace())
        text = next(Path(self.tmp.name).glob("video-eval-*.md")).read_text(encoding="utf-8")
        self.assertIn("## 清单核对", text)
        self.assertIn("手指畸变", text)
        self.assertIn("清单未逐条回答", text)
        self.assertIn("## 镜头数", text)
        self.assertIn("| a | 4 | 3 | ❌ |", text)


class NormalizeIssuesTest(unittest.TestCase):
    """issues 严重度规整：只有带合法 severity 的对象才进 major/minor，其余归 unknown。"""

    def test_severity_buckets(self):
        iss = jv.normalize_issues({"issues": [
            {"text": "面部漂移", "severity": "major"},
            {"text": "背景偏软", "severity": "minor"},
            {"text": "大写也算", "severity": "MAJOR"},
        ]})
        self.assertEqual([x["text"] for x in iss["major"]], ["面部漂移", "大写也算"])
        self.assertEqual([x["text"] for x in iss["minor"]], ["背景偏软"])
        self.assertEqual(iss["unknown"], [])

    def test_legacy_string_issues_are_unknown(self):
        """旧 schema 的字符串 issues 没有严重度 → unknown，不得当成 major 压档。"""
        iss = jv.normalize_issues({"issues": ["00:07 手指畸变"]})
        self.assertEqual(iss["major"], [])
        self.assertEqual(iss["minor"], [])
        self.assertEqual(iss["unknown"][0]["severity"], "unknown")
        self.assertIn("手指畸变", iss["unknown"][0]["text"])

    def test_malformed_entries_are_not_guessed(self):
        iss = jv.normalize_issues({"issues": [
            {"text": "缺严重度"}, {"severity": "major"},
            {"text": "枚举外", "severity": "severe"}, 123, None,
        ]})
        self.assertEqual(iss["major"], [])
        self.assertEqual(iss["minor"], [])
        self.assertEqual(len(iss["unknown"]), 5)

    def test_non_list_is_empty(self):
        self.assertEqual(jv.normalize_issues({})["major"], [])
        self.assertEqual(jv.normalize_issues({"issues": "x"})["unknown"], [])


class IssueSeverityVerdictTest(unittest.TestCase):
    """严重度与 na 通道：major / na 压 warn，纯 minor 不压档（pass 档必须仍可达）。"""

    HARD = {"hard_fail": [], "warn": []}

    def _jd(self, issues=None, checks=None, verdict="pass"):
        jd = {"verdict": verdict, "scores": dict(GOOD_SCORES), "raw_ok": True}
        if issues is not None:
            jd["issues"] = issues
        if checks is not None:
            jd["checks"] = checks
        return jd

    def _ck(self, avoid="no", contain="yes"):
        return [{"item": "男主角", "kind": "contain", "result": contain},
                {"item": "面部漂移", "kind": "avoid", "result": avoid}]

    def _case_ck(self):
        return _case(must_contain=["男主角"], must_avoid=["面部漂移"])

    def test_major_issue_downgrades_pass_to_warn(self):
        jd = self._jd(issues=[{"text": "00:02 面部漂移", "severity": "major"}],
                      checks=self._ck())
        self.assertEqual(jv.verdict_of(self.HARD, jd, self._case_ck()), "warn")

    def test_minor_only_keeps_pass(self):
        """纯 minor 不压档 —— 评审习惯性总会写轻微瑕疵，全压会让 pass 恒 0。"""
        jd = self._jd(issues=[{"text": "降采样偏软", "severity": "minor"},
                              {"text": "背景细节模糊", "severity": "minor"}],
                      checks=self._ck())
        self.assertEqual(jv.verdict_of(self.HARD, jd, self._case_ck()), "pass")

    def test_no_issue_and_all_checked_reaches_pass(self):
        """正向可达：issues 空 + 清单全答 + 无 na → pass。"""
        jd = self._jd(issues=[], checks=self._ck())
        self.assertEqual(jv.verdict_of(self.HARD, jd, self._case_ck()), "pass")

    def test_legacy_string_issues_do_not_downgrade(self):
        """旧记录按现行规则重算时不得被压档：严重度未知 ≠ major。"""
        jd = self._jd(issues=["00:07 手指畸变"], checks=self._ck())
        self.assertEqual(jv.verdict_of(self.HARD, jd, self._case_ck()), "pass")

    def test_na_downgrades_pass_to_warn(self):
        """未验证 ≠ 已验证无问题：清单判 na 压到 warn（与 refs_missing 同构）。"""
        jd = self._jd(issues=[], checks=self._ck(avoid="na"))
        self.assertEqual(jv.verdict_of(self.HARD, jd, self._case_ck()), "warn")

    def test_avoid_policy_fail_not_masked_by_major(self):
        """major 不得把 EVAL_AVOID_HIT=fail 的 fail 档掩盖成 warn。"""
        jd = self._jd(issues=[{"text": "面部漂移", "severity": "major"}],
                      checks=self._ck(avoid="yes"))
        with patch.dict(os.environ, {"EVAL_AVOID_HIT": "fail"}):
            self.assertEqual(jv.verdict_of(self.HARD, jd, self._case_ck()), "fail")

    def test_major_applies_without_case(self):
        """没有清单（case 缺省）时 major 仍然压档：严重度不依赖清单存在。"""
        jd = self._jd(issues=[{"text": "面部漂移", "severity": "major"}])
        self.assertEqual(jv.verdict_of(self.HARD, jd), "warn")


class SummarizeIssuesTest(unittest.TestCase):
    def test_issues_grouped_by_severity(self):
        res = [{"id": "a", "verdict": "warn", "hard_fail": [], "hard_warn": [],
                "hard": {"hard_fail": [], "warn": []}, "hard_s": 1.0, "judge_s": 2.0,
                "judge": {"verdict": "warn", "raw_ok": True, "scores": dict(GOOD_SCORES),
                          "issues": [{"text": "面部漂移", "severity": "major"},
                                     {"text": "偏软", "severity": "minor"},
                                     "旧式字符串"]}}]
        s = eh._summarize(res, {"cases": []}, Namespace(no_judge=False))
        self.assertEqual(s["issues_by_severity"], {"major": 1, "minor": 1, "unknown": 1})
        sev = {i["issue"]: i["severity"] for i in s["issues"]}
        self.assertEqual(sev["面部漂移"], "major")
        self.assertEqual(sev["旧式字符串"], "unknown")


class PartialPathTest(unittest.TestCase):
    """draft 模式是临时评测，断点必须单独落盘，否则会覆盖正式评测集的断点。"""

    def test_draft_mode_uses_separate_partial(self):
        p = eh._partial_path(Namespace(from_draft="x/draft.json"))
        self.assertEqual(p.name, "eval-partial-draft.json")
        self.assertEqual(p.parent, eh.PARTIAL_PATH.parent)

    def test_normal_mode_uses_official_partial(self):
        self.assertEqual(eh._partial_path(Namespace()), eh.PARTIAL_PATH)
        self.assertEqual(eh._partial_path(Namespace(from_draft=None)), eh.PARTIAL_PATH)


if __name__ == "__main__":
    unittest.main(verbosity=2)
