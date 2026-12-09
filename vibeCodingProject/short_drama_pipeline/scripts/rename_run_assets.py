"""一次性重整：run 内产物改名 + 中间产物归 work/，与 config.py 的命名常量对齐。

改动三件事（均为改名，不动内容）：
1. 角色参考图拆名：character_ref.png → charref_generated.png（AI 锚定图）、
   char_ref.png → charref_uploaded.png（用户上传真人照）。旧名几乎同名、语义相反。
2. 静帧与复跑 take 归拢：lead_s{sid}_shot{shid}.png → scene_{sid}_shot{shid}_still_lead.png、
   scene_{sid}_shot{shid}_taker.mp4 → scene_{sid}_shot{shid}_retake.mp4。
3. 中间产物进 work/：scene_*_raw.mp4 / scene_*_lastframe.jpg / scene_*_audio.mp3。

同步改写引用这些文件名的配置（续跑会读，漏改会静默丢参考图）：
run 内 checkpoint.json / storyboard.json、评测集 eval-based-loop/data/golden.json。
历史报告 data/reports/ 是当时的记录快照，刻意不改。

幂等：目标名已存在则跳过，可重复执行。
用法：
  .venv/bin/python scripts/rename_run_assets.py --dry-run
  .venv/bin/python scripts/rename_run_assets.py
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config  # noqa: E402

RUNS = config.RUNS_DIR
EVAL_JSONS = [os.path.join(config.PROJECT_DIR, "eval-based-loop", "data", "golden.json")]

# 完整文件名 → 新名（正则须全匹配，避免误伤路径或文案里的片段）
RENAME = [
    (re.compile(r"^character_ref\.png$"), lambda m: config.CHARREF_GENERATED),
    (re.compile(r"^char_ref\.png$"), lambda m: config.CHARREF_UPLOADED),
    (re.compile(r"^lead_s(\d+)_shot(\d+)\.png$"),
     lambda m: f"scene_{m.group(1)}_shot{m.group(2)}{config.STILL_LEAD_SUFFIX}"),
    (re.compile(r"^scene_(\d+)_shot(\d+)_taker\.mp4$"),
     lambda m: f"scene_{m.group(1)}_shot{m.group(2)}_{config.RETAKE_NAME}.mp4"),
]
# 文案/路径里出现的裸文件名（子串替换；只用于确知含文件名的字符串值）
INLINE = [
    (re.compile(r"character_ref\.png"), config.CHARREF_GENERATED),
    (re.compile(r"char_ref\.png"), config.CHARREF_UPLOADED),
    (re.compile(r"lead_s(\d+)_shot(\d+)\.png"),
     lambda m: f"scene_{m.group(1)}_shot{m.group(2)}{config.STILL_LEAD_SUFFIX}"),
    (re.compile(r"scene_(\d+)_shot(\d+)_taker\.mp4"),
     lambda m: f"scene_{m.group(1)}_shot{m.group(2)}_{config.RETAKE_NAME}.mp4"),
]
TO_WORK = [
    re.compile(r"^scene_\d+_raw\.mp4$"),
    re.compile(r"^scene_\d+_lastframe\.jpg$"),
    re.compile(r"^scene_\d+_audio\.mp3$"),
]


def new_name(name: str):
    for pat, fn in RENAME:
        m = pat.match(name)
        if m:
            return fn(m)
    return None


def fix_value(v: str):
    """JSON 字符串值：完整文件名优先按 RENAME 改，否则按 INLINE 改文案里的裸名。"""
    n = new_name(v)
    if n:
        return n
    out = v
    for pat, rep in INLINE:
        out = pat.sub(rep, out)
    return out if out != v else None


def fix_obj(o):
    """递归改写 JSON 结构里的字符串值，返回 (新结构, 是否改动)。"""
    if isinstance(o, dict):
        out, ch = {}, False
        for k, v in o.items():
            nv, c = fix_obj(v)
            out[k] = nv
            ch = ch or c
        return out, ch
    if isinstance(o, list):
        out, ch = [], False
        for v in o:
            nv, c = fix_obj(v)
            out.append(nv)
            ch = ch or c
        return out, ch
    if isinstance(o, str):
        nv = fix_value(o)
        return (nv, True) if nv else (o, False)
    return o, False


def build_plan():
    """返回 [(src, dst)]，src/dst 均为绝对路径。"""
    plan = []
    for d in sorted(os.listdir(RUNS)):
        rd = os.path.join(RUNS, d)
        if not os.path.isdir(rd):
            continue
        work = os.path.join(rd, config.WORK_SUBDIR)
        for f in sorted(os.listdir(rd)):
            src = os.path.join(rd, f)
            if not os.path.isfile(src):
                continue
            if any(p.match(f) for p in TO_WORK):
                plan.append((src, os.path.join(work, f)))
                continue
            n = new_name(f)
            if n:
                plan.append((src, os.path.join(rd, n)))
    return plan


def build_json_plan():
    """返回 [(path, 新文本)]，只含确有改动的文件。"""
    out = []
    targets = list(EVAL_JSONS)
    for d in sorted(os.listdir(RUNS)):
        rd = os.path.join(RUNS, d)
        for name in ("checkpoint.json", "storyboard.json"):
            p = os.path.join(rd, name)
            if os.path.isfile(p):
                targets.append(p)
    for p in targets:
        try:
            raw = open(p, encoding="utf-8").read()
            obj = json.loads(raw)
        except (OSError, json.JSONDecodeError) as e:
            print(f"  ⚠️ 跳过 {p}：{type(e).__name__}")
            continue
        new_obj, ch = fix_obj(obj)
        if not ch:
            continue
        out.append((p, json.dumps(new_obj, ensure_ascii=False)))
    return out


def _is_renamed_ref(r: str) -> bool:
    """该引用是否属于本次改名的名字（改后新名或漏改的旧名）。"""
    return (r in (config.CHARREF_GENERATED, config.CHARREF_UPLOADED,
                  "character_ref.png", "char_ref.png")
            or config.STILL_LEAD_SUFFIX in r
            or r.startswith("lead_s")
            or r.endswith("_taker.mp4")
            or r.endswith(f"_{config.RETAKE_NAME}.mp4"))


def verify():
    """改名后校验：本次改名涉及的引用与评测集路径必须都能读到。

    返回 (errors, warnings)：errors 为本次改名引入的问题，warnings 为与本次
    无关的既有缺失（如 run_014 的 custom_*.png 早已不在磁盘）。
    """
    errs, warns = [], []
    for d in sorted(os.listdir(RUNS)):
        rd = os.path.join(RUNS, d)
        p = os.path.join(rd, "checkpoint.json")
        if not os.path.isfile(p):
            continue
        try:
            ck = json.load(open(p, encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        refs = []
        if ck.get("char_ref_image"):
            refs.append(ck["char_ref_image"])
        for it in (ck.get("images") or {}).get("stills") or []:
            if isinstance(it, dict) and it.get("local"):
                refs.append(it["local"])
        for c in ck.get("custom_images") or []:
            refs.append(c)
        for r in refs:
            if not isinstance(r, str) or os.path.isabs(r):
                continue
            if os.path.isfile(os.path.join(rd, r)):
                continue
            msg = f"{d}/checkpoint 引用缺失：{r}"
            (errs if _is_renamed_ref(r) else warns).append(msg)
    for p in EVAL_JSONS:
        if not os.path.isfile(p):
            continue
        try:
            g = json.load(open(p, encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        for c in g.get("cases") or []:
            v = c.get("video")
            if v and not os.path.isfile(os.path.join(config.OUTPUT_DIR, v)):
                errs.append(f"{os.path.basename(p)} {c.get('case_id')} video 不可读：{v}")
            for r in c.get("refs") or []:
                if not os.path.isfile(os.path.join(config.OUTPUT_DIR, r)):
                    errs.append(f"{os.path.basename(p)} {c.get('case_id')} refs 不可读：{r}")
    # 旧名文件不应再出现在任何 run 里
    for d in sorted(os.listdir(RUNS)):
        rd = os.path.join(RUNS, d)
        if not os.path.isdir(rd):
            continue
        for f in os.listdir(rd):
            if new_name(f) or any(p.match(f) for p in TO_WORK):
                errs.append(f"{d} 仍有未改名的文件：{f}")
    return errs, warns


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="只预览，不落盘")
    args = ap.parse_args()

    plan = build_plan()
    jplan = build_json_plan()
    print(f"文件改名 {len(plan)} 项，配置改写 {len(jplan)} 个")
    for src, dst in plan:
        mark = "  " if os.path.isfile(dst) else "→ "
        print(f"  {mark}{os.path.relpath(src, config.OUTPUT_DIR)}"
              f"  →  {os.path.relpath(dst, config.OUTPUT_DIR)}")
    for p, _ in jplan:
        print(f"  ✎ {os.path.relpath(p, config.PROJECT_DIR)}")
    if args.dry_run:
        print("\n（dry-run，未落盘）")
        return

    done = skipped = 0
    for src, dst in plan:
        if os.path.isfile(dst):
            print(f"  ⏭ 目标已存在，跳过：{os.path.relpath(dst, config.OUTPUT_DIR)}")
            skipped += 1
            continue
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        os.rename(src, dst)
        done += 1
    for p, text in jplan:
        with open(p, "w", encoding="utf-8") as f:
            f.write(text)
    print(f"\n✅ 改名 {done} 项，跳过 {skipped} 项，配置改写 {len(jplan)} 个")

    errs, warns = verify()
    if warns:
        print("\n⚠️ 既有缺失（与本次改名无关，未处理）：")
        for w in warns:
            print("  " + w)
    if errs:
        print("\n❌ 校验失败：")
        for b in errs:
            print("  " + b)
        sys.exit(1)
    print("✅ 校验通过：改名涉及的引用与评测集路径全部可读，无旧名残留")


if __name__ == "__main__":
    main()
