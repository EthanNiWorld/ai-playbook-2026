"""离线回放真实 MV 案例：只读取既有产物与报告，不调用任何生成 API。"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from fractions import Fraction
from pathlib import Path

LOOP_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = LOOP_DIR.parent
WORKSPACE_ROOT = PROJECT_ROOT.parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

import qa  # noqa: E402
from runtime import atomic_write_json, file_sha256  # noqa: E402

CASES_DIR = LOOP_DIR / "cases"
DEFAULT_OUTPUT = LOOP_DIR / "reports" / "latest.json"


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def resolve_run_dir(case: dict) -> Path:
    path = (PROJECT_ROOT / case["run_dir"]).resolve()
    if path != WORKSPACE_ROOT and WORKSPACE_ROOT not in path.parents:
        raise ValueError("run_dir 超出工作区")
    if not path.is_dir():
        raise FileNotFoundError(f"案例目录不存在：{case['run_dir']}")
    return path


def resolve_artifacts(case: dict, run_dir: Path) -> dict[str, Path]:
    resolved = {}
    for name, relative in case.get("artifacts", {}).items():
        path = (run_dir / relative).resolve()
        if run_dir not in path.parents:
            raise ValueError(f"产物路径逃逸：{relative}")
        if not path.is_file():
            raise FileNotFoundError(f"缺少产物：{relative}")
        resolved[name] = path
    return resolved


def evaluate_case(case: dict) -> dict:
    checks = []

    def check(name: str, passed: bool, observed, expected) -> None:
        checks.append({"name": name, "pass": bool(passed), "observed": observed, "expected": expected})

    run_dir = resolve_run_dir(case)
    artifacts = resolve_artifacts(case, run_dir)
    expect = case.get("expect", {})
    observed = {}

    if "audio" in artifacts:
        duration = qa.media_duration(artifacts["audio"])
        observed["audio_duration"] = round(duration, 3)
        if "audio_max_sec" in expect:
            check("audio_max_sec", duration <= expect["audio_max_sec"], round(duration, 3), expect["audio_max_sec"])

    if "asr" in artifacts:
        asr = load_json(artifacts["asr"])
        observed["asr"] = {
            "pass": asr.get("pass"),
            "avg_ratio": asr.get("avg_ratio"),
            "lines_ge_090": asr.get("lines_ge_090"),
            "lines_total": asr.get("lines_total"),
        }
        if "asr_pass" in expect:
            check("asr_pass", asr.get("pass") is expect["asr_pass"], asr.get("pass"), expect["asr_pass"])
        if "asr_avg_min" in expect:
            check("asr_avg_min", float(asr.get("avg_ratio") or 0) >= expect["asr_avg_min"],
                  asr.get("avg_ratio"), expect["asr_avg_min"])
        if "asr_lines_ge_090" in expect:
            check("asr_lines_ge_090", asr.get("lines_ge_090") == expect["asr_lines_ge_090"],
                  asr.get("lines_ge_090"), expect["asr_lines_ge_090"])
        if expect.get("asr_structure_clean"):
            issues = asr.get("structure_issues") or []
            missing = asr.get("missing_timed_lines") or []
            extra = asr.get("extra_timed_lines") or []
            check("asr_structure_clean", not issues and not missing and not extra,
                  {"issues": issues, "missing": missing, "extra": extra}, "全部为空")

    if "previous_asr" in artifacts:
        previous = load_json(artifacts["previous_asr"])
        observed["previous_asr"] = {
            "avg_ratio": previous.get("avg_ratio"),
            "lines_ge_090": previous.get("lines_ge_090"),
            "lines_total": previous.get("lines_total"),
        }

    for artifact_name, count_name in (("storyboard", "storyboard_count"), ("shorts", "shorts_count")):
        if artifact_name not in artifacts:
            continue
        rows = load_json(artifacts[artifact_name])
        if not isinstance(rows, list):
            raise ValueError(f"{artifact_name} 必须是数组")
        observed[artifact_name] = {"count": len(rows)}
        if count_name in expect:
            check(count_name, len(rows) == expect[count_name], len(rows), expect[count_name])
        if artifact_name == "shorts" and "short_duration_range" in expect:
            low, high = expect["short_duration_range"]
            durations = [float(row["duration"]) for row in rows]
            observed[artifact_name]["durations"] = durations
            check("short_duration_range", all(low <= value <= high for value in durations),
                  durations, [low, high])

    delivery = {}
    if "delivery" in artifacts:
        delivery = load_json(artifacts["delivery"])
        observed["delivery"] = {
            "status": delivery.get("status"), "overall_pass": delivery.get("overall_pass"),
            "producer": delivery.get("producer"),
        }
        if "delivery_overall_pass" in expect:
            check("delivery_overall_pass", delivery.get("overall_pass") is expect["delivery_overall_pass"],
                  delivery.get("overall_pass"), expect["delivery_overall_pass"])
        if "producer" in expect:
            check("producer", delivery.get("producer") == expect["producer"],
                  delivery.get("producer"), expect["producer"])

    if case.get("based_on_case"):
        source_case = load_json(CASES_DIR / f"{case['based_on_case']}.json")
        source_dir = resolve_run_dir(source_case)
        source_artifacts = resolve_artifacts(source_case, source_dir)
        assembly = load_json(artifacts["assembly"])
        post_for_lineage = load_json(artifacts["postprocess"])
        source_hash = file_sha256(source_artifacts["audio"])
        matched = source_hash == delivery.get("song_sha256") == assembly.get("audio_sha256")
        check("source_audio_hash_match", matched, matched, True)
        check("assembly_report_matches_delivery", delivery.get("assembly") == assembly,
              delivery.get("assembly") == assembly, True)
        clean_match = (
            assembly.get("output") == post_for_lineage.get("input")
            and assembly.get("output_sha256") == post_for_lineage.get("input_sha256")
            and assembly.get("output_sha256") == file_sha256(artifacts["clean"])
        )
        check("derived_clean_lineage", clean_match, clean_match, True)
        input_matches = []
        for item in assembly.get("video_files") or []:
            path = (run_dir / item.get("file", "")).resolve()
            input_matches.append(
                run_dir in path.parents and path.is_file() and item.get("sha256") == file_sha256(path)
            )
        check("assembly_input_files", bool(input_matches) and all(input_matches), input_matches, "全部真实文件哈希一致")
        final_match = post_for_lineage.get("output_sha256") == file_sha256(artifacts["final"])
        check("derived_final_lineage", final_match, final_match, True)
        if "opening" in artifacts:
            opening_report = load_json(artifacts["opening"])
            opening_hash = file_sha256(artifacts["opening_video"])
            check("opening_report_matches_delivery", delivery.get("opening") == opening_report,
                  delivery.get("opening") == opening_report, True)
            check("opening_output_matches_clean",
                  opening_report.get("output_sha256") == assembly.get("output_sha256"),
                  opening_report.get("output_sha256") == assembly.get("output_sha256"), True)
            opening_match = any(
                item.get("file") == artifacts["opening_video"].name and item.get("sha256") == opening_hash
                for item in assembly.get("video_files") or []
            )
            check("opening_video_hash", opening_match, opening_match, True)
        if case.get("editorial_source_case"):
            editorial_case = load_json(CASES_DIR / f"{case['editorial_source_case']}.json")
            editorial_dir = resolve_run_dir(editorial_case)
            editorial_artifacts = resolve_artifacts(editorial_case, editorial_dir)
            editorial_hash = file_sha256(editorial_artifacts["clean"])
            editorial_assembly = load_json(editorial_artifacts["assembly"])
            editorial_match = (
                editorial_hash == editorial_assembly.get("output_sha256")
                == assembly.get("editorial_source_sha256") == opening_report.get("source_clean_sha256")
            )
            check("editorial_source_hash", editorial_match, editorial_match, True)
        if "source_asr_pass" in expect:
            source_asr = load_json(source_artifacts["asr"])
            check("source_asr_pass", source_asr.get("pass") is expect["source_asr_pass"],
                  source_asr.get("pass"), expect["source_asr_pass"])

    if "postprocess" in artifacts:
        post = load_json(artifacts["postprocess"])
        observed["postprocess"] = {
            "status": post.get("status"), "lyric_count": post.get("lyric_count"),
            "audio_streams": post.get("audio_streams"),
        }
        if "postprocess_lyrics" in expect:
            check("postprocess_lyrics", post.get("lyric_count") == expect["postprocess_lyrics"],
                  post.get("lyric_count"), expect["postprocess_lyrics"])
        if "postprocess_audio_streams" in expect:
            check("postprocess_audio_streams", (post.get("audio_streams") or 0) >= expect["postprocess_audio_streams"],
                  post.get("audio_streams"), expect["postprocess_audio_streams"])
        if expect.get("postprocess_visibility"):
            differences = [row.get("difference", 0) for row in post.get("visibility_checks", [])]
            check("postprocess_visibility", bool(differences) and all(value >= 0.5 for value in differences),
                  differences, "全部 >= 0.5")

    if "final" in artifacts:
        probe = qa.probe_video(artifacts["final"])
        observed["final"] = probe
        final_expect = expect.get("final") or {}
        if "max_sec" in final_expect:
            check("final_max_sec", probe["duration"] <= final_expect["max_sec"],
                  probe["duration"], final_expect["max_sec"])
        if "width" in final_expect:
            check("final_width", probe["width"] == final_expect["width"], probe["width"], final_expect["width"])
        if "height" in final_expect:
            check("final_height", probe["height"] == final_expect["height"], probe["height"], final_expect["height"])
        if "fps" in final_expect:
            fps = float(Fraction(probe["frame_rate"]))
            check("final_fps", abs(fps - final_expect["fps"]) <= 0.1, fps, final_expect["fps"])

    technical_pass = all(item["pass"] for item in checks)
    needs_review = bool(case.get("known_defects")) or bool(case.get("manual_review_required"))
    verdict = "fail" if not technical_pass else "needs_review" if needs_review else "pass"
    return {
        "id": case["id"],
        "title": case["title"],
        "scope": case["scope"],
        "execution": case["execution"],
        "verdict": verdict,
        "technical_pass": technical_pass,
        "run_dir": case["run_dir"],
        "checks": checks,
        "observed": observed,
        "known_defects": case.get("known_defects") or [],
        "historical_defects": case.get("historical_defects") or {},
        "limitations": case.get("limitations") or [],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="离线回放 MV 真实案例，不调用生成 API")
    parser.add_argument("--case", help="只回放指定 case id")
    parser.add_argument("--strict", action="store_true", help="needs_review 也返回非零退出码")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    paths = sorted(CASES_DIR.glob("*.json"))
    if args.case:
        paths = [path for path in paths if path.stem == args.case]
    if not paths:
        print("没有匹配的案例")
        return 1

    results = []
    for path in paths:
        case = load_json(path)
        try:
            result = evaluate_case(case)
        except Exception as exc:
            result = {
                "id": case.get("id", path.stem), "title": case.get("title", path.stem),
                "verdict": "fail", "technical_pass": False,
                "checks": [{"name": "evaluation_error", "pass": False,
                            "observed": type(exc).__name__, "expected": "可回放"}],
                "error": str(exc),
            }
        results.append(result)
        failed = [item["name"] for item in result.get("checks", []) if not item.get("pass")]
        print(f"{result['id']}: {result['verdict']}" + (f"；未过项={failed}" if failed else ""))

    summary = {
        "total": len(results),
        "pass": sum(item["verdict"] == "pass" for item in results),
        "needs_review": sum(item["verdict"] == "needs_review" for item in results),
        "fail": sum(item["verdict"] == "fail" for item in results),
    }
    report = {
        "schema_version": "mv-eval-report/v1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "mode": "offline_replay_no_api",
        "summary": summary,
        "cases": results,
    }
    atomic_write_json(args.output, report)
    print(f"汇总：{summary}；报告={args.output}")
    if summary["fail"]:
        return 1
    if args.strict and summary["needs_review"]:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
