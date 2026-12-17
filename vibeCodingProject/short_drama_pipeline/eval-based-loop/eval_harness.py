"""成片评测闭环：build（挖存量 run → golden set）/ run（回放评测 + 基线对比）

沿用 presale eval-based-loop 的思维模式：
  - 分层判据：代码层硬门（judge_video.hard_checks）优先于 VLM 评审结论（verdict_of）
  - 评审可用性：raw_ok 区分「评审没给出可用结果」与「评审判 warn」，避免 pass 恒 0
  - 基线对比 _compare：硬门退化一票否决 / judge 退化提示复跑 / 通过率↑或持平且 p95↓ → 改进；
    只在两边都有的 case 上比，并按现行规则对两侧重算
  - 断点续跑 data/eval-partial.json + --resume（逐 case 落盘，评审并发）
  - 报告只给结论与候选优化方向，绝不自动改流水线代码

评测对象：只收 TARGET_VIDEO_MODEL（默认 happywan-prime）产出的原始成片
scene_{sid}_take{take}.mp4，不评测 IMS 字幕擦除 / 剪辑后的加工产物。

用法：
  .venv/bin/python eval-based-loop/eval_harness.py build [--runs run_005_...] [--no-anchor]
  .venv/bin/python eval-based-loop/eval_harness.py run [--ids <前缀>] [--limit N] [--resume]
        [--no-judge] [--no-asr] [--save-baseline] [--baseline <json>]
"""
import argparse
import json
import os
import re
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PROJECT = ROOT.parent
sys.path.insert(0, str(PROJECT))
sys.path.insert(0, str(ROOT))

import config  # noqa: E402
import judge_video as jv  # noqa: E402
from llm_client import Qwen4MaxClient  # noqa: E402

DATA = ROOT / "data"
GOLDEN_PATH = DATA / "golden.json"
PARTIAL_PATH = DATA / "eval-partial.json"
BASELINE_PATH = DATA / "baseline.json"
REPORT_DIR = DATA / "reports"

ANCHOR_PROMPT = """你是短剧成片评测集设计员。根据场景描述与台词，提炼该场景成片的评测锚点。

<scene_prompt>
{scene_prompt}
</scene_prompt>
<dialogue>
{dialogue}
</dialogue>
<character_ref_prompt>
{char_ref}
</character_ref_prompt>

锚点用途：must_contain / must_avoid 会作为评审员的核对清单，focus 是该场景最该盯的一点。
must_avoid 只写「生视频易发的生成瑕疵」（如手指畸变、乱码文字、变脸、物体融化、
口型不同步），不要写内容合规或剧情偏好。

输出严格 JSON（不要 markdown 代码块、不要任何额外文字）：
{{"must_contain":["画面必须出现的元素/动作/道具，3-6 条，每条 ≤20 字"],
  "must_avoid":["必须避免的生成瑕疵，3-5 条，每条 ≤20 字"],
  "focus":"该场景评审最该盯的一点，≤40 字"}}"""

_DIM_HINT = {
    "identity": "人物一致性偏低 → 核对多参考图顺序与角色锚定图质量；单场景过长时人物漂移概率上升",
    "realism": "真实度偏低（AI 感重）→ 在 scene_prompt 补真实摄影质感描述，去掉易致塑料感/过度锐化的词",
    "fluency": "流畅性偏低 → 先看静帧/卡顿硬指标；必要时缩短单场景时长或减少镜头数",
    "narrative": "叙事符合度偏低 → scene_prompt 的镜头设计过密或过虚，考虑拆场景",
    "dialogue": "口型同步偏低 → 台词过长/语速与镜头时长不匹配；台词内容本身看 dialogue_sim",
}
_HARD_HINT = {
    "missing_video": "成片缺失 → 视频任务未成功，查 checkpoint 的 task 状态",
    "no_video_stream": "无视频流 → 下载文件损坏，重下",
    "aspect_mismatch": "画幅与 ratio 不符 → 核对 ONESHOT_RATIO 与平台实际输出",
    "fps_off": "帧率非 24 → 核对 HappyWan 输出规格与中间转码环节",
    "duration_out_of_range": "时长越界 → 平台 <8s 档位短时长故障或超 45s 上限",
    "no_audio": "缺音轨 → 核对 ONESHOT_AUDIO 与平台返回",
    "silent_audio": "全静音 → 原生台词语音未生成，检查 prompt 里台词的写法",
    "black_frames": "黑场 → 平台生成异常，建议重提该场景",
    "dialogue_missing": "台词严重不符 → 台词过长或被模型改写，考虑拆句",
}
_WARN_HINT = {
    "pixel_budget_off": "像素档位偏差 → 核对档位表 PIXEL_BUDGET 是否覆盖该 resolution/ratio 组合",
    "duration_short": "时长偏短 → 平台实际输出短于请求，节奏会偏快",
    "freeze_frames": "静帧累计 ≥2s → 画面定格，可能是镜头设计要求或生成卡顿",
    "dialogue_weak": "台词相似度 0.60~0.85 → 有漏读/改写，未到严重程度",
    "asr_failed": "ASR 不可用 → 台词项未验证（本项缺失不等于通过）",
    "refs_missing": "评测集配了参考图但文件不存在 → identity 维度不可判，先查 run 目录",
    "volume_unknown": "音量未取到 → volumedetect 无输出，音轨可能异常",
}


def _ts() -> str:
    return time.strftime("%Y%m%d_%H%M%S")


def _load_json(p, default=None):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return default


def _atomic_write(p: Path, obj) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
    os.replace(tmp, p)


def _load_set() -> dict:
    return _load_json(GOLDEN_PATH, {}) or {}


def _partial_path(args) -> Path:
    """断点文件：draft 模式是临时评测，必须单独落盘。

    共用 eval-partial.json 会把正式评测集的断点记录整体覆盖掉
    （不带 --resume 时 partial 初始化为空，再整份写回）。
    """
    if getattr(args, "from_draft", None):
        return PARTIAL_PATH.with_name("eval-partial-draft.json")
    return PARTIAL_PATH


def _load_partial(path: Path = PARTIAL_PATH) -> dict:
    return _load_json(path, {}) or {}


def _avg(vals):
    return round(sum(vals) / len(vals), 1) if vals else 0.0


def _percentile(vals, p):
    if not vals:
        return 0.0
    s = sorted(vals)
    k = max(0, min(len(s) - 1, int(round(p / 100 * (len(s) - 1)))))
    return round(s[k], 1)


# ---------- build ----------

def _rel_dir(d) -> str:
    """run 目录相对 OUTPUT_DIR 的 POSIX 路径。

    run 已分区到 output/runs/，评测集里的 case_id / run / video / refs 一律记
    相对 OUTPUT_DIR 的路径（不落本地绝对路径）。旧布局（run 直接在 output/ 下）
    算出来就是 run 目录名本身，两种布局都兼容。
    """
    try:
        return Path(d).resolve().relative_to(Path(config.OUTPUT_DIR).resolve()).as_posix()
    except ValueError:
        return Path(d).name


def _scan_runs(runs=None) -> list:
    out = []
    # 取 RUNS_DIR 的目录名拼到当前 OUTPUT_DIR 下（而不是直接用 config.RUNS_DIR）：
    # 后者在 import 时就固定了，测试 patch OUTPUT_DIR 时会扫到真实 output/runs。
    root = Path(config.OUTPUT_DIR) / os.path.basename(config.RUNS_DIR)
    for d in sorted(root.glob("run_*")):
        if not d.is_dir():
            continue
        # --runs 传 basename 或带 runs/ 前缀的都接受
        if runs and d.name not in runs and _rel_dir(d) not in runs:
            continue
        out.append(d)
    return out


def _refs_of(d: Path, ck: dict) -> list:
    """参考图：角色锚定图优先，其后按 checkpoint 里的客户图顺序（与 prompt 的「图N」对应）。"""
    refs = []
    for name in config.CHARREF_CANDIDATES:
        if (d / name).is_file():
            refs.append(name)
            break
    for name in ck.get("custom_images") or []:
        if (d / name).is_file() and name not in refs:
            refs.append(name)
    if len(refs) <= 1:
        for p in sorted(d.glob("custom_*")):
            if p.suffix.lower() in (".jpg", ".jpeg", ".png") and p.name not in refs:
                refs.append(p.name)
    return refs[:4]


def _collect_cases(run_dirs: list) -> list:
    """只收目标视频模型产出的原始成片，每个场景的每个 take 一条 case。"""
    cases = []
    for d in run_dirs:
        rel_dir = _rel_dir(d)
        board = _load_json(d / "storyboard.json")
        if not board:
            continue
        ck = _load_json(d / "checkpoint.json", {}) or {}
        rep = _load_json(d / "report.json", {}) or {}
        by_scene = {}
        for t in ck.get("video_tasks") or []:
            if t.get("model") == jv.TARGET_VIDEO_MODEL:
                by_scene.setdefault(t.get("scene_id"), []).append(t)
        if not by_scene and jv.TARGET_VIDEO_MODEL in (rep.get("models_used") or []):
            # 兜底：老 run 无 video_tasks 时按 report.models_used + 目录内 take 文件推断
            for p in sorted(d.glob("scene_*_take*.mp4")):
                m = re.match(r"scene_(\d+)_take(\d+)\.mp4$", p.name)
                if m:
                    by_scene.setdefault(int(m.group(1)), []).append(
                        {"scene_id": int(m.group(1)), "take_id": int(m.group(2)),
                         "model": jv.TARGET_VIDEO_MODEL})
        if not by_scene:
            continue
        refs = _refs_of(d, ck)
        for sc in board.get("scenes") or []:
            for t in by_scene.get(sc.get("id"), []):
                take = t.get("take_id", 0)
                rel = f"{rel_dir}/scene_{sc['id']}_take{take}.mp4"
                if not (Path(config.OUTPUT_DIR) / rel).is_file():
                    continue
                lines = jv.oneshot_lines(sc)
                # P0-4：分镜自带的验收清单优先于事后 LLM 提炼（生成与验收同源——
                # 清单与 scene_prompt 出自同一次生成，不会出现「生成按 A 写、验收按 B 判」）。
                # 老分镜没有 checklist 字段时保持空，cmd_build 仍走 _extract_anchor。
                cl = sc.get("checklist") or {}
                mc = [str(x).strip() for x in (cl.get("must_contain") or []) if str(x).strip()][:6]
                ma = [str(x).strip() for x in (cl.get("must_avoid") or []) if str(x).strip()][:5]
                cases.append({
                    "case_id": f"{rel_dir}#s{sc['id']}t{take}",
                    "run": rel_dir,
                    "title": board.get("title", ""),
                    "scene_id": sc["id"],
                    "take_id": take,
                    "video": rel,
                    "refs": [f"{rel_dir}/{n}" for n in refs],
                    "model": t.get("model"),
                    "resolution": t.get("resolution") or config.ONESHOT_RESOLUTION,
                    "ratio": config.ONESHOT_RATIO,
                    "audio_expected": config.ONESHOT_AUDIO,
                    "expected_duration": jv.oneshot_duration(sc),
                    "expected_shots": len(sc.get("shots") or []),
                    "scene_prompt": sc.get("scene_prompt") or sc.get("desc") or "",
                    "char_ref_prompt": board.get("character_ref_prompt") or "",
                    "dialogue_lines": lines,
                    "dialogue_expected": "".join(lines),
                    "must_contain": mc, "must_avoid": ma,
                    "focus": str(cl.get("focus") or "")[:80],
                    "checklist_source": "storyboard" if (mc or ma) else "",
                })
    return cases


def _chat_json(client, prompt: str, max_tokens: int = 1200, retries: int = 2):
    """文本 LLM → JSON 对象（解析失败重试；最终失败返回 {} 与错误串）。"""
    err = ""
    for i in range(retries):
        try:
            text = client.chat([{"role": "user", "content": prompt}], temperature=0,
                               max_tokens=max_tokens, enable_thinking=False)
            obj = jv.extract_json(text)
            if obj:
                return obj, ""
            err = "json_parse_failed"
        except Exception as e:
            err = f"{type(e).__name__}: {str(e)[:160]}"
        time.sleep(1 + i * 2)
    return {}, err


def _extract_anchor(client, case: dict) -> dict:
    """LLM 提炼该场景的评测锚点（must_contain / must_avoid / focus）。"""
    prompt = ANCHOR_PROMPT.format(
        scene_prompt=(case.get("scene_prompt") or "")[:3000],
        dialogue=(case.get("dialogue_expected") or "（无台词）")[:800],
        char_ref=(case.get("char_ref_prompt") or "（无）")[:800])
    obj, err = _chat_json(client, prompt)
    out = {"must_contain": [str(x)[:40] for x in (obj.get("must_contain") or [])][:6],
           "must_avoid": [str(x)[:40] for x in (obj.get("must_avoid") or [])][:5],
           "focus": str(obj.get("focus") or "")[:80]}
    if not obj:
        out["anchor_error"] = err or "empty"
    return out


def cmd_build(args) -> None:
    run_dirs = _scan_runs(args.runs)
    cases = _collect_cases(run_dirs)
    if args.limit:
        cases = cases[:args.limit]
    print(f"扫描 {len(run_dirs)} 个 run 目录，命中 {jv.TARGET_VIDEO_MODEL} 产出 {len(cases)} 个 case")
    if not cases:
        print("❌ 没有可评测的成片（确认 run 目录含 scene_*_take*.mp4 且模型匹配）")
        sys.exit(2)
    if not args.no_anchor:
        client = Qwen4MaxClient()
        ok = 0
        for c in cases:
            if c.get("checklist_source") == "storyboard":
                ok += 1
                print(f"  {c['case_id']}: focus={c.get('focus') or '（分镜未给 focus）'}"
                      f"  ✅ 用分镜自带清单（{len(c['must_contain'])}/{len(c['must_avoid'])} 条）")
                continue
            anchor = _extract_anchor(client, c)
            c.update(anchor)
            if not anchor.get("anchor_error"):
                ok += 1
            print(f"  {c['case_id']}: focus={anchor.get('focus') or '（提炼失败）'}"
                  + (f"  ⚠️ {anchor['anchor_error']}" if anchor.get("anchor_error") else ""))
        print(f"锚点就绪 {ok}/{len(cases)}")
    s = {"ts": _ts(), "video_model": jv.TARGET_VIDEO_MODEL, "judge_model": jv.JUDGE_MODEL,
         "runs": [_rel_dir(d) for d in run_dirs], "cases": cases}
    _atomic_write(GOLDEN_PATH, s)
    print(f"✅ 评测集已写 {GOLDEN_PATH}（{len(cases)} case）")


# ---------- run ----------

def _judge_one(client, case: dict, hard: dict):
    t0 = time.time()
    jd = jv.judge(case, case["video"], hard, client=client)
    return jd, round(time.time() - t0, 1)


def _rel_to_output(p: Path) -> str:
    """成片/参考图一律记成相对 OUTPUT_DIR 的路径（评测集不落本地绝对路径）。"""
    try:
        return str(Path(p).resolve().relative_to(Path(config.OUTPUT_DIR).resolve()))
    except ValueError:
        return str(p)


def _cases_from_draft(draft_path: Path, videos: list) -> list:
    """探测脚本产物 → case：draft.json 给台词真值/prompt/时长/画幅，成片由 --video 给。

    探测产物（output/probe_oneshot_scene/）不在 run_* 目录结构里，_collect_cases 的三道
    门槛（run_ 前缀目录、storyboard.json、scene_{id}_take{take}.mp4）全都对不上，
    所以单开入口——否则每次迭代的成片都绕过评测，只能靠目视。

    draft 可选 refs 字段覆盖参考图（用于「同一张锚定图配不同版本成片」的对照实验）；
    缺省按 images 顺序映射 ref1..refN（已存在的裁剪产物，不重新生成）。
    """
    d = _load_json(draft_path)
    if not d:
        return []
    prompt = str(d.get("prompt") or "")
    lines = [str(x) for x in (d.get("lines") or [])]
    rel_dir = _rel_to_output(draft_path.parent)
    refs = d.get("refs")
    if refs is None:
        refs = [f"ref{i}.jpg" for i in range(1, len(d.get("images") or []) + 1)]
    refs = [r if str(r).startswith("/") else f"{rel_dir}/{r}" for r in refs]
    shots = len(set(re.findall(r"镜头\s*(\d+)", prompt)))
    # draft 可选手写清单（must_contain / must_avoid / focus）；都没有时标 anchor_error，
    # 让报告能区分「没清单」与「清单核对通过」。
    must_contain = [str(x) for x in (d.get("must_contain") or [])]
    must_avoid = [str(x) for x in (d.get("must_avoid") or [])]
    cases = []
    for v in videos:
        vp = Path(v)
        if not vp.is_file():
            print(f"  ⚠️ 成片不存在，跳过：{v}")
            continue
        cases.append({
            "case_id": f"probe_{vp.stem}", "run": rel_dir, "scene_id": 1, "take_id": 0,
            "video": _rel_to_output(vp), "refs": refs, "model": jv.TARGET_VIDEO_MODEL,
            "resolution": d.get("resolution") or config.ONESHOT_RESOLUTION,
            "ratio": d.get("ratio") or config.ONESHOT_RATIO, "audio_expected": True,
            "expected_duration": int(d.get("duration") or 0), "expected_shots": shots,
            "scene_prompt": prompt, "char_ref_prompt": "",
            "dialogue_lines": lines, "dialogue_expected": "".join(lines),
            "must_contain": must_contain, "must_avoid": must_avoid,
            "focus": str(d.get("focus") or ""),
            "anchor_error": "" if (must_contain or must_avoid)
                            else "draft 模式未给清单（手写 must_contain/must_avoid 或走 build 提炼）",
        })
    return cases


def _draft_set(draft_path: Path, videos: list) -> dict:
    """--from-draft 的评测集：只在本进程内用，不写 golden.json（不污染正式评测集）。"""
    cases = _cases_from_draft(draft_path, videos)
    print(f"draft 模式：{draft_path.name} + {len(videos)} 个成片 → {len(cases)} 个 case")
    return {"ts": _ts(), "video_model": jv.TARGET_VIDEO_MODEL, "judge_model": jv.JUDGE_MODEL,
            "runs": [], "cases": cases, "source": "draft"}


def cmd_run(args) -> None:
    if getattr(args, "from_draft", None):
        s = _draft_set(Path(args.from_draft), args.video or [])
    else:
        s = _load_set()
    if not s.get("cases"):
        print("❌ 无评测集，先跑 build（或用 --from-draft 配 --video）")
        sys.exit(2)
    cases = s["cases"]
    if args.ids:
        cases = [c for c in cases if any(c["case_id"] == i or c["case_id"].startswith(i)
                                         for i in args.ids)]
    if args.limit:
        cases = cases[:args.limit]
    if not cases:
        print("❌ --ids/--limit 过滤后没有 case")
        sys.exit(2)

    partial_path = _partial_path(args)
    partial = _load_partial(partial_path) if args.resume else {}
    todo = [c for c in cases
            if not (partial.get(c["case_id"]) or {}).get("hard")
            or (not args.no_judge and (partial.get(c["case_id"]) or {}).get("judge") is None)]
    print(f"评测 {len(cases)} 个 case（本次待跑 {len(todo)}，续跑 {len(cases) - len(todo)}）")

    # 硬指标串行：ffmpeg 单遍扫描 + ASR，口径稳定
    for c in todo:
        video = jv.resolve(c["video"])
        t0 = time.time()
        hard = jv.hard_checks(c, video, with_asr=not args.no_asr)
        rec = partial.get(c["case_id"]) or {}
        rec.update({"id": c["case_id"], "run": c["run"], "scene_id": c["scene_id"],
                    "take_id": c["take_id"], "hard": hard,
                    "hard_s": round(time.time() - t0, 1)})
        rec.setdefault("judge", None)
        rec.setdefault("judge_s", None)
        partial[c["case_id"]] = rec
        _atomic_write(partial_path, partial)
        flags = (hard.get("hard_fail") or []) + (hard.get("warn") or [])
        print(f"  [硬指标] {c['case_id']}: {rec['hard_s']}s"
              + (f"  ⚠️ {flags}" if flags else "  ✅"))

    if not args.no_judge:
        pend = [c for c in todo if partial[c["case_id"]].get("judge") is None]
        if pend:
            client = Qwen4MaxClient(model=jv.JUDGE_MODEL, timeout=300)
            with ThreadPoolExecutor(max_workers=jv.judge_concurrency()) as pool:
                futs = {pool.submit(_judge_one, client, c, partial[c["case_id"]]["hard"]): c
                        for c in pend}
                for f in as_completed(futs):
                    c = futs[f]
                    try:
                        jd, el = f.result()
                    except Exception as e:  # 评审异常不能伪装成通过
                        jd = {"raw_ok": False,
                              "error": f"{type(e).__name__}: {str(e)[:160]}"}
                        el = 0.0
                    rec = partial[c["case_id"]]
                    rec["judge"], rec["judge_s"] = jd, el
                    _atomic_write(partial_path, partial)
                    print(f"  [评审] {c['case_id']}: {el}s  verdict={jd.get('verdict')} "
                          f"raw_ok={jd.get('raw_ok')}  {str(jd.get('one_line') or '')[:60]}")

    results = []
    for c in cases:
        rec = partial.get(c["case_id"])
        if not rec:
            continue
        rec["hard_fail"] = rec.get("hard", {}).get("hard_fail") or []
        rec["hard_warn"] = list(rec.get("hard", {}).get("warn") or [])
        # 评测集配了参考图但实际没传进去 → identity 维度不可判，必须提醒而非当通过
        if (rec.get("judge") or {}).get("missing_refs"):
            rec["hard_warn"].append("refs_missing")
        rec["verdict"] = (jv.verdict_of({**rec["hard"], "warn": rec["hard_warn"]},
                                        rec["judge"], c)
                          if rec.get("judge") is not None
                          else ("fail" if rec["hard_fail"] else "warn" if rec["hard_warn"] else "pass"))
        results.append(rec)
    # 判定回写断点：--resume 或 --no-judge 续跑时读到的记录自带 verdict，
    # 否则 _verdict_recorded 拿不到判定（评审异常/未跑评审的记录也必须落盘）
    _atomic_write(partial_path, partial)

    summary = _summarize(results, s, args)
    base = _load_json(Path(args.baseline) if args.baseline else BASELINE_PATH)
    summary["compare"] = _compare(summary, base)
    _report(summary, args)
    if args.save_baseline:
        _atomic_write(BASELINE_PATH, summary)
        print(f"✅ 基线已写 {BASELINE_PATH}")
    print(f"通过率 {summary['accuracy']}%（pass {summary['verdicts'].get('pass', 0)} / "
          f"warn {summary['verdicts'].get('warn', 0)} / fail {summary['verdicts'].get('fail', 0)}）"
          f"  {summary['compare'].get('verdict', '')}")
    if summary["verdicts"].get("fail"):
        sys.exit(1)


def _verdict_recorded(r: dict) -> str:
    """报告里一条结果的最终判定，按现行规则读。

    旧报告可能没有 raw_ok（那时评审结果会被一律判 warn）；这里按现行规则重算，
    不必重跑。硬门失败、评审无可用结果、评审自判 warn/fail 的保持原判。
    """
    jd = r.get("judge") or {}
    if r.get("hard_fail") or jd.get("raw_ok") is not None or not jv.judge_valid(jd):
        return r["verdict"]
    return jv.verdict_of(r.get("hard") or {}, {**jd, "raw_ok": True})


def _summarize(results: list, s: dict, args) -> dict:
    n = len(results)
    verdicts = Counter(r["verdict"] for r in results)
    dims = {}
    for r in results:
        for k, v in ((r.get("judge") or {}).get("scores") or {}).items():
            if isinstance(v, int) and not isinstance(v, bool):
                dims.setdefault(k, []).append(v)
    dim_stats = {k: {"n": len(v), "avg": round(sum(v) / len(v), 2),
                     "min": min(v), "max": max(v)} for k, v in dims.items()}
    # 未验证维度（评审给 null）单独统计：null 不参与均分，也不当弱项，
    # 但「未验证」不等于「没问题」，必须在报告里显式列出
    null_dims = dict(Counter(k for r in results
                             for k, v in ((r.get("judge") or {}).get("scores") or {}).items()
                             if v is None))
    jl = [r["judge_s"] for r in results if isinstance(r.get("judge_s"), (int, float))]
    hl = [r["hard_s"] for r in results if isinstance(r.get("hard_s"), (int, float))]
    # issues 按严重度归类。旧 schema 的字符串 issues 没有严重度 → 归 unknown，
    # 不参与压档（normalize_issues 的约定），但必须显式列出而不是丢弃。
    issues = []
    sev_count = {"major": 0, "minor": 0, "unknown": 0}
    for r in results:
        iss = jv.normalize_issues(r.get("judge") or {})
        for sev in ("major", "minor", "unknown"):
            for x in iss[sev]:
                issues.append({"id": r["id"], "issue": x["text"], "severity": sev})
                sev_count[sev] += 1
    # 清单核对：按 case 逐条统计。「没清单」「清单未逐条回答」「答了否」三者必须分开，
    # 否则提炼失败会伪装成「核对通过」。
    case_by_id = {c["case_id"]: c for c in (s.get("cases") or [])}
    per_case = []
    for r in results:
        chk = jv.normalize_checks(r.get("judge") or {}, case_by_id.get(r["id"]) or {})
        per_case.append({"id": r["id"], **chk})
    checks = {
        "per_case": per_case,
        "avoid_hit_total": sum(len(x["avoid_hit"]) for x in per_case),
        "contain_no_total": sum(len(x["contain_no"]) for x in per_case),
        "unanswered": [x["id"] for x in per_case
                       if x["expected"] and x["answered"] < x["expected"]],
        "no_checklist": [x["id"] for x in per_case if not x["expected"]],
        "anchor_failed": [c["case_id"] for c in (s.get("cases") or [])
                          if c.get("anchor_error")],
    }
    return {
        "ts": _ts(), "n": n,
        "accuracy": round(verdicts.get("pass", 0) / n * 100, 1) if n else 0.0,
        "verdicts": dict(verdicts), "dims": dim_stats, "null_dims": null_dims,
        "hard_fail_top": dict(Counter(x for r in results for x in r.get("hard_fail") or [])),
        "hard_warn_top": dict(Counter(x for r in results for x in r.get("hard_warn") or [])),
        "latency": {"avg": _avg(jl), "p95": _percentile(jl, 95),
                    "max": round(max(jl), 1) if jl else 0.0, "n": len(jl)},
        "hard_latency": {"avg": _avg(hl), "p95": _percentile(hl, 95),
                         "max": round(max(hl), 1) if hl else 0.0, "n": len(hl)},
        "video_model": s.get("video_model"), "judge_model": jv.JUDGE_MODEL,
        "rubric_version": jv.RUBRIC_VERSION,
        "judge_thinking": jv.judge_thinking_name(),
        "judge_concurrency": jv.judge_concurrency(),
        "judge_skipped": bool(args.no_judge),
        "avoid_hit_policy": jv.avoid_hit_policy(),
        "checks": checks,
        "issues": issues, "issues_by_severity": sev_count, "results": results,
    }


def _compare(cur: dict, base: dict | None) -> dict:
    """本次 vs 基线：通过率/耗时 delta + 逐 case 判定迁移 + 迭代结论。

    迭代判据（准确性优先，耗时并列）：
      - 硬门退化（pass→fail 且含 hard_fail）是一票否决；
      - judge 判定退化（无 hard_fail）可能是评审噪声，提示复跑；
      - 通过率↑ 或 持平且 p95↓ → 改进。
    通过率与逐 case 判定按现行规则对两份报告重算，只在两边都有的 case 上比。
    """
    if not base:
        return {"has_base": False}
    cl, bl = cur["latency"], base.get("latency", {})
    bver = {x["id"]: _verdict_recorded(x) for x in base.get("results") or []}
    cver = {x["id"]: _verdict_recorded(x) for x in cur["results"]}
    chard = {x["id"]: x.get("hard_fail") for x in cur["results"]}
    common = [k for k in cver if k in bver]
    if common:
        ca = round(sum(cver[k] == "pass" for k in common) / len(common) * 100, 1)
        ba = round(sum(bver[k] == "pass" for k in common) / len(common) * 100, 1)
    else:
        ca, ba = cur["accuracy"], base.get("accuracy", 0)
    acc_d = round(ca - ba, 1)
    lat_p95_d = round(cl["p95"] - bl.get("p95", 0), 1)
    regress, improve, hard_regress = [], [], []
    for cid, cv in cver.items():
        if cid not in bver:
            continue
        bv = bver[cid]
        if bv == "pass" and cv == "fail":
            regress.append(cid)
            if chard.get(cid):
                hard_regress.append(cid)
        elif bv in ("fail", "warn") and cv == "pass":
            improve.append(cid)
    if hard_regress:
        verdict = "❌ 不可接受：硬门退化"
    elif regress:
        verdict = "⚠️ judge 判定退化（可能噪声，建议复跑确认）"
    elif acc_d > 0 or (acc_d == 0 and lat_p95_d < -1):
        verdict = "✅ 改进"
    elif acc_d < 0:
        verdict = "⚠️ 通过率下降"
    elif lat_p95_d > 1:
        verdict = "⚠️ 耗时上升（准确性持平）"
    else:
        verdict = "➖ 基本持平"
    # 判据版本变更优先于一切结论：RUBRIC 或判定规则改了，新旧口径不可比，
    # 拿旧基线算出的 delta 没有意义（只有 judge_thinking 检查时这类对比会静默通过）。
    rub_changed = base.get("rubric_version", "?") != cur.get("rubric_version", "?")
    if rub_changed:
        verdict = "⚠️ 判据版本变更，基线不可比（请用 --save-baseline 重立基线）"
    return {
        "has_base": True, "base_ts": base.get("ts", "?"),
        "accuracy": ca, "base_accuracy": ba, "acc_delta": acc_d,
        "lat_p95_delta": lat_p95_d, "regressions": regress,
        "improvements": improve, "hard_regressions": hard_regress,
        "base_judge_thinking": base.get("judge_thinking", "?"),
        "judge_thinking_changed": base.get("judge_thinking", "?") != cur["judge_thinking"],
        "base_rubric_version": base.get("rubric_version", "?"),
        "rubric_version_changed": rub_changed,
        "verdict": verdict,
    }


def _report(summary: dict, args) -> None:
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    ts = summary["ts"]
    jp = REPORT_DIR / f"video-eval-{ts}.json"
    _atomic_write(jp, summary)
    L = [f"# 成片评测报告 {ts}", "",
         f"- 评测对象：`{summary['video_model']}` 原始成片（scene_*_take*.mp4），{summary['n']} 个 case",
         f"- 评审模型：`{summary['judge_model']}`"
         + ("（本次未跑评审，仅硬指标）" if summary["judge_skipped"]
            else f"（思考 {summary['judge_thinking']}，并发 {summary['judge_concurrency']}）"),
         f"- 判据版本：`{summary.get('rubric_version')}`"
         f"（must_avoid 命中档位 `{summary.get('avoid_hit_policy')}`）",
         f"- 通过率 **{summary['accuracy']}%**（pass {summary['verdicts'].get('pass', 0)} / "
         f"warn {summary['verdicts'].get('warn', 0)} / fail {summary['verdicts'].get('fail', 0)}）",
         f"- 耗时：评审 avg {summary['latency']['avg']}s / p95 {summary['latency']['p95']}s / "
         f"max {summary['latency']['max']}s；硬指标 avg {summary['hard_latency']['avg']}s", ""]
    if summary["dims"]:
        L += ["## 维度均分", "", "| 维度 | n | avg | min | max |", "|---|---|---|---|---|"]
        for k in jv.DIMENSIONS:
            d = summary["dims"].get(k)
            if d:
                L.append(f"| {k} | {d['n']} | {d['avg']} | {d['min']} | {d['max']} |")
        L.append("")
    if summary.get("null_dims"):
        L += ["## 未验证维度（评审给 null）", "",
              "> null 不计入均分也不算弱项，但「未验证」不等于「没问题」；"
              "连续多次出现同一维度 null 时先查判据（prompt 是否让它无法判断）。", "",
              "| 维度 | 次数 |", "|---|---|"]
        L += [f"| {k} | {v} |" for k, v in sorted(summary["null_dims"].items(),
                                                 key=lambda x: -x[1])]
        L.append("")
    if summary["hard_fail_top"] or summary["hard_warn_top"]:
        L += ["## 代码层命中", "", "| 类型 | 项 | 次数 |", "|---|---|---|"]
        for k, v in sorted(summary["hard_fail_top"].items(), key=lambda x: -x[1]):
            L.append(f"| 硬门 | {k} | {v} |")
        for k, v in sorted(summary["hard_warn_top"].items(), key=lambda x: -x[1]):
            L.append(f"| 提醒 | {k} | {v} |")
        L.append("")
    L += ["## 逐 case", "",
          "| case | 判定 | 硬门 | 提醒 | identity | realism | fluency | narrative | dialogue | 一句话 |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for r in summary["results"]:
        sc = (r.get("judge") or {}).get("scores") or {}
        cells = [str(sc.get(k, "-")) for k in jv.DIMENSIONS]
        L.append(f"| {r['id']} | {r['verdict']} | {','.join(r.get('hard_fail') or []) or '-'} | "
                 f"{','.join(r.get('hard_warn') or []) or '-'} | " + " | ".join(cells)
                 + f" | {str((r.get('judge') or {}).get('one_line') or '')[:80]} |")
    L.append("")
    ck = summary.get("checks") or {}
    if ck.get("per_case"):
        L += ["## 清单核对", "",
              f"- must_avoid 命中 **{ck.get('avoid_hit_total', 0)}** 条"
              f"（命中档位 `{summary.get('avoid_hit_policy')}`）；"
              f"must_contain 缺失 {ck.get('contain_no_total', 0)} 条"]
        for x in ck["per_case"]:
            for h in x["avoid_hit"]:
                L.append(f"- ❌ `{x['id']}` 命中「{h['item']}」"
                         + (f" @ {h['at']}" if h.get("at") else ""))
        if ck.get("unanswered"):
            L.append(f"- ⚠️ 清单未逐条回答（answered < expected）：{ck['unanswered']}")
        if ck.get("no_checklist"):
            L.append(f"- ⚠️ 无清单可核对（未提炼或提炼失败）：{ck['no_checklist']}")
        if ck.get("anchor_failed"):
            L.append(f"- ⚠️ 锚点提炼失败：{ck['anchor_failed']}")
        L.append("")
    shot_rows = [((r.get("hard") or {}).get("shots_expected"),
                  (r.get("hard") or {}).get("shots_detected"), r["id"])
                 for r in summary["results"] if (r.get("hard") or {}).get("shots_expected")]
    if shot_rows:
        L += ["## 镜头数（信息项）", "",
              "> scene detection 检出值，阈值 0.3 未标定；与期望不一致不判失败。", "",
              "| case | 期望 | 检出 | 一致 |", "|---|---|---|---|"]
        for exp, det, cid in shot_rows:
            mark = "-" if det is None else ("✅" if det == exp else "❌")
            L.append(f"| {cid} | {exp} | {det if det is not None else '探测失败'} | {mark} |")
        L.append("")
    if summary["issues"]:
        sev = summary.get("issues_by_severity") or {}
        L += ["## 评审问题清单", "",
              f"- major **{sev.get('major', 0)}** 条（存在任一条即压到 warn）"
              f" / minor {sev.get('minor', 0)} 条（不压档）"
              f" / 严重度未知 {sev.get('unknown', 0)} 条（旧判据记录，不参与压档）", ""]
        L += [f"- `{i['id']}` [{i.get('severity', 'unknown')}] {i['issue']}"
              for i in summary["issues"]]
        L.append("")
    cmp = summary.get("compare") or {}
    if cmp.get("has_base"):
        L += ["## 基线对比", "",
              f"- 基线 {cmp['base_ts']}（思考档位 {cmp['base_judge_thinking']}"
              + ("，与本次不同，边界题可能翻转" if cmp["judge_thinking_changed"] else "") + "）",
              f"- 判据版本 {cmp.get('base_rubric_version', '?')} → {summary.get('rubric_version')}"
              + ("（**已变更，本节 delta 不可比**）" if cmp.get("rubric_version_changed") else ""),
              f"- 通过率 {cmp['base_accuracy']}% → {cmp['accuracy']}%（{cmp['acc_delta']:+.1f}）",
              f"- 评审 p95 {cmp['lat_p95_delta']:+.1f}s",
              f"- 退化：{cmp['regressions'] or '无'}（其中硬门退化 {cmp['hard_regressions'] or '无'}）",
              f"- 改进：{cmp['improvements'] or '无'}", f"- 结论：**{cmp['verdict']}**", ""]
    hints = [f"- {h}" for k, h in _HARD_HINT.items() if k in summary["hard_fail_top"]]
    hints += [f"- {h}" for k, h in _WARN_HINT.items() if k in summary["hard_warn_top"]]
    hints += [f"- {_DIM_HINT[k]}（均分 {summary['dims'][k]['avg']}）"
              for k in jv.DIMENSIONS
              if k in summary["dims"] and summary["dims"][k]["avg"] < 4]
    if hints:
        L += ["## 候选优化方向", "",
              "> 只给方向，报告不自动改流水线代码；改完用 `--save-baseline` 重立基线再对比。", ""]
        L += hints + [""]
    mp = REPORT_DIR / f"video-eval-{ts}.md"
    mp.write_text("\n".join(L), encoding="utf-8")
    print(f"📄 报告 {mp}\n📄 数据 {jp}")


def main():
    ap = argparse.ArgumentParser(description="成片评测闭环：build / run")
    ap.add_argument("cmd", choices=["build", "run"])
    ap.add_argument("--runs", nargs="+", default=None, help="build：只扫这些 run 目录名")
    ap.add_argument("--limit", type=int, default=None, help="只处理前 N 个 case")
    ap.add_argument("--ids", nargs="+", default=None, help="run：按 case_id 或前缀过滤")
    ap.add_argument("--resume", action="store_true",
                    help="run：从 data/eval-partial.json 续跑（已有硬指标/评审结果的 case 跳过）")
    ap.add_argument("--no-anchor", action="store_true", help="build：跳过 LLM 锚点提炼（离线）")
    ap.add_argument("--no-judge", action="store_true", help="run：只跑代码层硬指标，不调评审模型")
    ap.add_argument("--no-asr", action="store_true", help="run：跳过 ASR 台词回验")
    ap.add_argument("--save-baseline", action="store_true", help="run：把本次结果写为基线")
    ap.add_argument("--baseline", default=None, help="run：指定对比基线 json 路径")
    ap.add_argument("--from-draft", default=None,
                    help="run：改用探测脚本的 draft.json 生成 case（不进 golden.json）")
    ap.add_argument("--video", nargs="+", default=None,
                    help="run：配 --from-draft 使用的成片路径，可给多个（各建一个 case）")
    args = ap.parse_args()
    {"build": cmd_build, "run": cmd_run}[args.cmd](args)


if __name__ == "__main__":
    main()
