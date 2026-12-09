"""把历史 run 分叉成新 run，只重跑视频段（视频生成 / 口型 / 生成式编辑 / 合成配音）。

适用：视频模型换代后做同题 A/B（同分镜、同首帧剧照、同克隆音色），源 run 目录原样保留。
做法：新目录只带 storyboard.json + 首帧剧照 + 角色参考图，checkpoint 保留
theme/storyboard/images/qa_results/custom_*，清空 video_tasks/edit_tasks/ims_jobs 并去掉
finished；随后以 resume_dir=新目录 跑流水线（第 1-3 步全部复用，从视频步开始计费）。

注意：
- 分镜以源 run 的 storyboard.json 为准（人工编辑/rework 的最终权威版），不用 checkpoint
  内嵌快照；两者不一致时打印差异（speaker/台词/needs_lipsync），并以 storyboard.json 覆盖。
- 口型镜头的合规拦截（如 FaceDetectionSuspect）发生在任务执行阶段，降级链不覆盖，
  失败场景需用 scripts/rework_lipsync_scene.py 单场景重制。

用法：
  .venv/bin/python -u scripts/fork_video_rerun.py run_012_20261121_225209 run_013_20261122_103318
  加 --fork-only 只分叉不运行
"""
import os
import sys
import json
import shutil
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config


def _scene_sig(board):
    """按场景提取影响视频/音轨路由的字段，用于 storyboard.json 与 checkpoint 快照比对。"""
    out = []
    for s in board["scenes"]:
        out.append((s["id"], s.get("speaker"), s.get("dialogue"), s.get("voice_mood"),
                    [(sh.get("shot_id"), sh.get("duration"), bool(sh.get("needs_lipsync")),
                      sh.get("video_prompt")) for sh in s.get("shots", [])],
                    s.get("edit_instruction")))
    return out


def fork(src_name):
    src = os.path.join(config.OUTPUT_DIR, os.path.basename(src_name))
    ckpt = json.load(open(os.path.join(src, "checkpoint.json")))
    board_file = os.path.join(src, "storyboard.json")
    board = json.load(open(board_file)) if os.path.isfile(board_file) else ckpt["storyboard"]
    if _scene_sig(board) != _scene_sig(ckpt.get("storyboard") or {}):
        print(f"  ℹ️ {src_name}: storyboard.json 与 checkpoint 快照不一致，以 storyboard.json 为准")
    ckpt["storyboard"] = board

    os.makedirs(config.RUNS_DIR, exist_ok=True)
    seq = 1 + len([d for d in __import__("glob").glob(os.path.join(config.RUNS_DIR, "run_*"))
                   if os.path.isdir(d)])
    dst = os.path.join(config.RUNS_DIR, f"run_{seq:03d}_{datetime.now():%Y%m%d_%H%M%S}")
    os.makedirs(dst)
    copied = set()
    for name in ["storyboard.json", config.CHARREF_UPLOADED, "poster.png",
                 config.CHARREF_GENERATED]:
        p = os.path.join(src, name)
        if os.path.isfile(p):
            shutil.copy2(p, os.path.join(dst, name))
            copied.add(name)
    # 首帧剧照（images.stills[].local 为相对 run 目录的路径）
    for item in ckpt["images"]["stills"]:
        name = os.path.basename(item["local"])
        p = os.path.join(src, item["local"])
        if os.path.isfile(p):
            shutil.copy2(p, os.path.join(dst, name))
            copied.add(name)

    for key in ("video_tasks", "edit_tasks", "ims_jobs"):
        ckpt[key] = []
    ckpt.pop("finished", None)
    ckpt["models_used"] = [m for m in ckpt.get("models_used", [])
                           if not m.startswith(("wan", "happywan"))]
    ckpt["forked_from"] = os.path.basename(src)
    with open(os.path.join(dst, "checkpoint.json"), "w") as f:
        json.dump(ckpt, f, ensure_ascii=False, indent=2)
    print(f"  {src_name} → {os.path.basename(dst)}（复用 {len(copied)} 个文件，"
          f"{len(ckpt['images']['stills'])} 个镜头首帧）")
    return dst


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        sys.exit(__doc__)
    print("分叉：")
    targets = [fork(name) for name in args]
    if "--fork-only" in sys.argv:
        return
    from pipeline import ShortDramaPipeline
    for target in targets:
        print(f"\n\n######## 重跑视频段：{os.path.basename(target)} ########", flush=True)
        try:
            report = ShortDramaPipeline(resume_dir=target).run()
            print("models_used:", report.get("models_used"))
        except Exception as e:
            print(f"❌ {os.path.basename(target)} 运行异常：{type(e).__name__}: {e}", flush=True)


if __name__ == "__main__":
    main()
