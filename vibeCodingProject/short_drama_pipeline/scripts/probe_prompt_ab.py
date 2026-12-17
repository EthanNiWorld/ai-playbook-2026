"""prompt 模板 A/B 探针：同一分镜 + 同一参考图，只切换 SDP_PROMPT_V2，各出 N 条成片。

为什么不直接跑两条完整流水线：A/B 必须固定分镜、参考图、时长、画幅与验收清单，
唯一变量是 prompt 模板。完整流水线每次会重新生成分镜与参考图，变量不止一个，
出来的差异无法归因到模板。

两组 prompt 都用生产代码 ShortDramaPipeline._scene_oneshot_prompt 现拼（而不是在这里
另写一份），A/B 测的就是生产模板本身。

用法
  # 只打印两组 prompt 与差异，不提交任何任务（不产生费用）
  .venv/bin/python -u scripts/probe_prompt_ab.py --storyboard <分镜.json> --dry-run
  # 实际出片（付费），必须显式 --yes
  .venv/bin/python -u scripts/probe_prompt_ab.py --storyboard <分镜.json> \
      --refs a.jpg b.jpg --takes 3 --yes

产物：output/probes/prompt_ab_<时间戳>/{draft_A,draft_B}.json + films/{A,B}_take<i>.mp4
draft_*.json 可直接喂 eval_harness.py run --from-draft；两组共用同一份
must_contain / must_avoid（都取自分镜的 checklist），口径一致才可比。
"""
import argparse
import base64
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import config  # noqa: E402
from bailian_client import BailianAsyncClient  # noqa: E402
from pipeline import ShortDramaPipeline  # noqa: E402

# 新加坡列表价口径（config 注释，2026-12-08）：happywan-prime 480P 输出 $0.068/s。
# 720P 未核到官方单价，这里只按下限估算，实际以官方定价页为准。
PRICE_PER_SEC = 0.068


def data_uri(path, mime="image/jpeg"):
    return f"data:{mime};base64," + base64.b64encode(Path(path).read_bytes()).decode()


def build_prompts(board, sc, refs):
    """两组 prompt：唯一变量是 config.PROMPT_V2。

    用 __new__ 绕开 __init__（它会建 run 目录并拉起各客户端）；本脚本只需要
    _scene_oneshot_prompt 及其依赖的 custom_images。
    """
    p = ShortDramaPipeline.__new__(ShortDramaPipeline)
    p.custom_images = list(refs)
    out = {}
    for tag, flag in (("A", False), ("B", True)):
        config.PROMPT_V2 = flag
        out[tag] = p._scene_oneshot_prompt(sc, board=board)
    config.PROMPT_V2 = os.getenv("SDP_PROMPT_V2", "0") == "1"  # 还原进程初值
    return out, p


def main():
    ap = argparse.ArgumentParser(description="prompt 模板 A/B 探针（付费，需 --yes）")
    ap.add_argument("--storyboard", required=True, help="分镜 JSON（用哪个场景由 --scene 定）")
    ap.add_argument("--scene", type=int, default=None, help="场景 id，缺省取第一场")
    ap.add_argument("--refs", nargs="*", default=None, help="参考图路径，顺序即图号")
    ap.add_argument("--takes", type=int, default=3, help="每组出几条（生成有随机性，<3 没法看方差）")
    ap.add_argument("--resolution", default=None, help="缺省用 config.ONESHOT_RESOLUTION")
    ap.add_argument("--dry-run", action="store_true", help="只打印两组 prompt，不提交任务")
    ap.add_argument("--yes", action="store_true", help="确认付费提交")
    args = ap.parse_args()

    board = json.loads(Path(args.storyboard).read_text(encoding="utf-8"))
    scenes = board.get("scenes") or []
    sc = next((s for s in scenes if s.get("id") == args.scene), None) if args.scene else None
    sc = sc or (scenes[0] if scenes else None)
    if not sc:
        sys.exit("❌ 分镜里没有可用场景")
    refs = [str(Path(r).resolve()) for r in (args.refs or [])]
    missing = [r for r in refs if not Path(r).is_file()]
    if missing:
        sys.exit(f"❌ 参考图不存在：{missing}")
    if not refs:
        sys.exit("❌ 必须用 --refs 给出参考图（顺序即图号）；无参考图时两组 prompt 相同，A/B 无意义")

    prompts, p = build_prompts(board, sc, refs)
    duration = p._scene_oneshot_duration(sc)
    lines = p._scene_oneshot_lines(sc)
    resolution = args.resolution or config.ONESHOT_RESOLUTION
    cl = sc.get("checklist") or {}
    must_contain = [str(x) for x in (cl.get("must_contain") or [])]
    must_avoid = [str(x) for x in (cl.get("must_avoid") or [])]

    print(f"场景 {sc.get('id')}  时长 {duration}s  {resolution}/{config.ONESHOT_RATIO}  "
          f"参考图 {len(refs)} 张  每组 {args.takes} 条")
    for tag in ("A", "B"):
        print(f"\n{'=' * 70}\n[{tag} 组] prompt {len(prompts[tag])} 字"
              f"（{'SDP_PROMPT_V2=0 现状' if tag == 'A' else 'SDP_PROMPT_V2=1 增强'}）\n{'=' * 70}")
        print(prompts[tag])
    print(f"\n{'=' * 70}")
    print(f"字数差：{len(prompts['B']) - len(prompts['A']):+d}")
    print(f"验收清单：must_contain {len(must_contain)} 条 / must_avoid {len(must_avoid)} 条"
          + ("" if (must_contain or must_avoid) else "（分镜未给 checklist，评测会标 no_checklist）"))
    if args.dry_run:
        print("\n--dry-run：未提交任何任务。")
        return

    cost = PRICE_PER_SEC * duration * args.takes * 2
    print(f"\n⚠️ 即将提交 {args.takes * 2} 个 {config.VIDEO_MODEL} 任务"
          f"（{duration}s × {args.takes} 条 × 2 组），"
          f"按 480P 口径下限估算 ≈ ${cost:.2f}（实际以官方价与实际档位为准）")
    if not args.yes:
        sys.exit("未加 --yes，不提交。确认后重跑并加 --yes。")

    out_dir = Path(config.PROBES_DIR) / f"prompt_ab_{datetime.now():%Y%m%d_%H%M%S}"
    films = out_dir / "films"
    films.mkdir(parents=True, exist_ok=True)
    uris = [data_uri(r) for r in refs]
    cli = BailianAsyncClient()

    # 两段式：先串行提交拿 task_id，再统一轮询（与 pipeline 的异步结构同口径）
    tasks = []
    for tag in ("A", "B"):
        for i in range(args.takes):
            tid, model = cli.scene_oneshot(
                prompts[tag], uris, [config.VIDEO_MODEL], resolution=resolution,
                duration=duration, ratio=config.ONESHOT_RATIO, audio=True,
                return_last_frame=False)
            tasks.append({"tag": tag, "take": i, "task_id": tid, "model": model})
            print(f"已提交 [{tag}{i}] model={model} task_id={tid}", flush=True)
            time.sleep(2)

    t0 = time.time()
    pending = list(tasks)
    while pending:
        time.sleep(15)
        for t in list(pending):
            info = cli.query_task(t["task_id"])
            if not cli.is_terminal(info):
                continue
            pending.remove(t)
            o = info.get("output", {})
            status = o.get("task_status")
            if status != "SUCCEEDED":
                print(f"❌ [{t['tag']}{t['take']}] 终态={status} "
                      f"{json.dumps({k: o.get(k) for k in ('code', 'message')}, ensure_ascii=False)}",
                      flush=True)
                continue
            dst = films / f"{t['tag']}_take{t['take']}.mp4"
            cli.download(o.get("video_url"), str(dst))
            print(f"✅ [{t['tag']}{t['take']}] {dst.name}（累计 {time.time() - t0:.0f}s）", flush=True)

    # draft 落盘：两组除 prompt / variant / prompt_v2 外完全一致，评测口径才可比
    for tag in ("A", "B"):
        draft = {
            "variant": tag, "prompt_v2": tag == "B",
            "resolution": resolution, "ratio": config.ONESHOT_RATIO, "duration": duration,
            "prompt": prompts[tag], "lines": lines, "refs": refs,
            "must_contain": must_contain, "must_avoid": must_avoid,
            "focus": str(cl.get("focus") or ""),
        }
        (out_dir / f"draft_{tag}.json").write_text(
            json.dumps(draft, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n产物目录：{out_dir}")
    print("评测（两组各跑一次，B 组用 --baseline 指 A 组报告）：")
    for tag in ("A", "B"):
        print(f"  .venv/bin/python -u eval-based-loop/eval_harness.py run "
              f"--from-draft {out_dir}/draft_{tag}.json "
              f"--video {films}/{tag}_take*.mp4")


if __name__ == "__main__":
    main()
