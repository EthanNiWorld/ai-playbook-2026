"""一次性迁移：output/ 按产物类型分区 + run 内中间产物归 work/。

背景：output/ 顶层此前混放正式产出（run_*）、探测产物（probe_*）、日志（*.log）
与 uploads/；probe_oneshot_scene / probe_voice_ref 用固定目录名，多次运行互相覆盖。

用 rename 而非 copy：成片单条 20MB+，rename 不占额外空间且失败可原样移回。
--dry-run 只打印计划，不动任何文件。

注意：probe_oneshot_scene 内部按版本归档不在本脚本范围内（需人工判定版本归属）。
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import config  # noqa: E402

OUT = Path(config.OUTPUT_DIR)
RUNS = Path(config.RUNS_DIR)
PROBES = Path(config.PROBES_DIR)
LOGS = Path(config.LOGS_DIR)

# probe 目录改名：去掉 probe_ 前缀（分区已由 probes/ 表达）
PROBE_RENAME = {"probe_oneshot": "oneshot", "probe_happywan": "happywan",
                "probe_voice_ref": "voice_ref", "probe_oneshot_scene": "oneshot_scene",
                "probe_fl": "fl"}

# run 内中间产物：checkpoint 只引用 custom_*（相对 run 根），不引用这些，
# 故归入 work/ 不影响断点续跑。
WORK_PATTERNS = [re.compile(r"^bgm\.mp3$"), re.compile(r"^voice_\d+\.mp3$"),
                 re.compile(r"^sub_\d+\.png$"),
                 re.compile(r"^concat(_dub|_s\d+)?\.txt$"), re.compile(r"^backup_")]

EVAL_JSONS = sorted((ROOT / "eval-based-loop" / "data").glob("*.json"))

PLAN = []


def plan(src: Path, dst: Path) -> None:
    if src.exists():
        PLAN.append((src, dst))


def build_plan() -> None:
    for d in sorted(OUT.glob("run_*")):
        if d.is_dir():
            plan(d, RUNS / d.name)
    # 中间产物归 work/：run 目录整体 rename 之后，内部文件的源路径已经变成
    # runs/ 下的新位置，故必须按「迁移后位置」再查一遍（重跑时也靠这段补齐）。
    for base in (OUT, RUNS):
        for d in sorted(base.glob("run_*")):
            if not d.is_dir():
                continue
            for f in sorted(d.iterdir()):
                if any(p.match(f.name) for p in WORK_PATTERNS):
                    plan(f, d / config.WORK_SUBDIR / f.name)
    for d in sorted(OUT.glob("probe_*")):
        if not d.is_dir():
            continue
        m = re.match(r"^(.*?)(_\d{8}_\d{6})?$", d.name)
        stem, ts = m.group(1), m.group(2) or ""
        base = PROBE_RENAME.get(stem, stem.replace("probe_", ""))
        plan(d, PROBES / f"{base}{ts}")
    for f in sorted(OUT.glob("*.log")):
        plan(f, LOGS / f.name)


def rewrite_eval_paths() -> list:
    """评测集里的路径相对 OUTPUT_DIR，迁移后要给 run_/probe_ 补分区前缀。

    run 侧用负向断言排除已带 runs/ 前缀的路径，避免重复加前缀。
    """
    changed = []
    for p in EVAL_JSONS:
        try:
            s = json.dumps(json.loads(p.read_text(encoding="utf-8")), ensure_ascii=False)
        except (json.JSONDecodeError, OSError):
            continue
        new = re.sub(r"(?<![\w/])run_(\d{3}_\d{8}_\d{6})", r"runs/run_\1", s)
        for old, base in PROBE_RENAME.items():
            new = new.replace(f'"{old}', f'"probes/{base}')
            new = new.replace(f"/{old}", f"/probes/{base}")
        if new != s:
            changed.append((p, new))
    return changed


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="只打印计划，不动文件")
    args = ap.parse_args()

    build_plan()
    changed = rewrite_eval_paths()
    print(f"计划移动 {len(PLAN)} 项：")
    for src, dst in PLAN:
        print(f"  {src.relative_to(OUT)}  →  {dst.relative_to(OUT)}")
    print(f"\n评测集路径需更新 {len(changed)} 个：{[p.name for p, _ in changed]}")

    if args.dry_run:
        print("\n--dry-run：未动任何文件")
        return

    for d in (RUNS, PROBES, LOGS):
        d.mkdir(parents=True, exist_ok=True)
    failed = []
    for src, dst in PLAN:
        try:
            dst.parent.mkdir(parents=True, exist_ok=True)
            src.rename(dst)
        except OSError as e:
            failed.append((src, dst, str(e)))
    for p, new in changed:
        p.write_text(new, encoding="utf-8")
    print(f"\n✅ 迁移完成，移动 {len(PLAN) - len(failed)}/{len(PLAN)} 项")
    for src, dst, err in failed:
        print(f"  ❌ {src} → {dst}: {err}")


if __name__ == "__main__":
    main()
