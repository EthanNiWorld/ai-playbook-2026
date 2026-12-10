"""短剧批量生产流水线 · 北京节点 demo 入口。

用法：
  python run_demo.py                        # 默认跑一遍完整流水线（场景数 AI 自动，全自动）
  python run_demo.py --scenes 2            # 人工指定 2 场（0=AI 自动）
  python run_demo.py --manual               # 打磨模式：分镜/图像/验收/视频四步后人工确认
  python run_demo.py --pressure 30          # 附加 30 秒任务状态查询压测（观测限流）
  python run_demo.py --ims-real             # IMS 走真实 SDK（需开通+凭证）
  python run_demo.py --resume               # 断点续跑：从最新未完成 run 的 checkpoint 继续
  python run_demo.py --storyboard 分镜.json --custom-images a.jpg b.jpg c.jpg
                                              # 预置分镜：跳过 qwen4-max 分镜，分镜里的「图N」对应图片顺序
"""
import argparse
import json
import glob
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import config
from pipeline import ShortDramaPipeline
from task_manager import TaskManager


def find_resumable_run():
    """找最新的未完成 run 目录（有 checkpoint 且未标记 finished）。"""
    best = None
    runs = sorted(glob.glob(os.path.join(config.RUNS_DIR, "run_*")),
                  key=os.path.getmtime)  # 按修改时间取最新，不依赖命名规则
    for d in runs:
        ckpt_path = os.path.join(d, "checkpoint.json")
        if not os.path.isfile(ckpt_path):
            continue
        try:
            with open(ckpt_path) as f:
                ckpt = json.load(f)
        except (json.JSONDecodeError, OSError):
            continue
        if ckpt.get("storyboard") and not ckpt.get("finished"):
            best = d
    return best


def make_cli_confirm():
    """CLI 打磨确认回调：回车=继续 / e=分镜改好了按新内容继续 / r=重新生成本步 / n=终止。

    返回 (action, edited)：action ∈ continue/redo/abort；分镜步骤的 e 会重新
    读入 storyboard.json（人工编辑后的内容），后续图片/视频按新分镜走。
    """
    def confirm(step, payload):
        while True:
            opts = "回车=继续下一步"
            if step == "storyboard":
                opts += "  e=已改好storyboard.json，按新分镜继续"
            if step != "video":  # 视频任务已计费，不提供重做（终止后可手动删 checkpoint 里的 video_tasks 再续跑）
                opts += "  r=重新生成本步"
            opts += "  n=终止（可 --resume 续跑）"
            cmd = input(f"  👉 {opts} > ").strip().lower()
            if cmd in ("", "y", "c", "continue"):
                return "continue", None
            if cmd == "r" and step != "video":
                return "redo", None
            if cmd == "n":
                return "abort", None
            if cmd == "e" and step == "storyboard":
                path = payload["path"]
                try:
                    with open(path) as f:
                        board = json.load(f)
                    if not isinstance(board.get("scenes"), list) or not board["scenes"]:
                        raise ValueError("scenes 不能为空")
                    return "continue", board
                except (json.JSONDecodeError, ValueError, OSError) as e:
                    print(f"  ⚠️ 读取 {os.path.basename(path)} 失败：{e}，请改好后重试")
            else:
                print("  ⚠️ 无法识别的指令，请重新输入")
    return confirm


def main():
    parser = argparse.ArgumentParser(description="短剧生产流水线 demo（北京节点）")
    parser.add_argument("--theme", default="都市逆袭短剧")
    parser.add_argument("--scenes", type=int, default=0,
                        help="场景数：0=AI 自动（qwen4-max 分镜时按剧情复杂度决定，默认），1-3 人工指定")
    parser.add_argument("--custom-images", nargs="*", default=None, metavar="IMG",
                        help="客户图库模式：传入图片路径（可多张），看图写分镜且客户图直接作首帧，跳过 AI 生图")
    parser.add_argument("--voice", default=None, metavar="VOICE_ID",
                        help="克隆音色 ID（音色复刻产物），配音与口型驱动用客户本人的声音")
    parser.add_argument("--voice-map", default=None, metavar="JSON",
                        help="多角色音色映射 JSON，如 '{\"马老师\": \"voice-id-a\", \"于总\": \"voice-id-b\"}'，按分镜 speaker 路由")
    parser.add_argument("--char-ref", default=None, metavar="IMG",
                        help="女主角真实照片参考：图库模式下用它把客户图里的女主角重制为照片人物（换人保景）；"
                             "AI 生图模式下替代锚定图，海报/首帧直接生成照片人物")
    parser.add_argument("--ims-real", action="store_true", help="IMS 走真实 SDK 调用")
    parser.add_argument("--resume", action="store_true",
                        help="断点续跑：从最新未完成 run 的 checkpoint 继续（忽略 --theme/--scenes）")
    parser.add_argument("--storyboard", default=None, metavar="JSON",
                        help="预置分镜 JSON 文件：跳过 qwen4-max 分镜直接按该分镜生产；"
                             "分镜里的「图N」对应 --custom-images 的传入顺序（非图库模式只有图1=角色锚定图）")
    parser.add_argument("--manual", action="store_true",
                        help="打磨模式：分镜/图像/验收/视频四个步骤后暂停，人工确认后再继续（可重做/终止）")
    parser.add_argument("--dubbed", action="store_true",
                        help="额外输出带字幕版 final_dubbed.mp4（默认不输出；也可用 SDP_DUBBED=1）")
    parser.add_argument("--pressure", type=int, default=0, metavar="SECONDS",
                        help="流水线完成后附加 N 秒状态查询压测（验证 500 QPS 需求）")
    parser.add_argument("--qps", type=float, default=10,
                        help="轮询目标 QPS（压测模式下也作为爬坡上限）")
    args = parser.parse_args()

    # 整场一镜默认不输出字幕版；--dubbed 显式打开（环境变量 SDP_DUBBED=1 等效）
    config.DUBBED_FINAL = config.DUBBED_FINAL or args.dubbed

    if not config.check_credentials():
        sys.exit(1)

    resume_dir = None
    if args.resume:
        resume_dir = find_resumable_run()
        if resume_dir is None:
            print("❌ 没有可续跑的任务（未找到未完成的 checkpoint）")
            sys.exit(1)
        print(f"♻️ 断点续跑: {resume_dir}")

    if args.storyboard and args.resume:
        print("ℹ️ 续跑以 checkpoint 内的分镜为准，--storyboard 不生效")

    preset_board = None
    if args.storyboard:
        try:
            with open(args.storyboard) as f:
                preset_board = json.load(f)
            ShortDramaPipeline.validate_storyboard(preset_board)
        except (OSError, ValueError) as e:  # ValueError 含 JSON 解析失败
            print(f"❌ --storyboard 加载失败: {e}")
            sys.exit(1)
        print(f"预置分镜：「{preset_board.get('title', '')}」{len(preset_board['scenes'])} 场，跳过 qwen4-max 分镜")

    custom_imgs = None
    if args.custom_images:
        custom_imgs = [p for p in args.custom_images if os.path.isfile(p)]
        if not custom_imgs:
            print("❌ --custom-images 指定的图片均不存在")
            sys.exit(1)
        print(f"图库模式：{len(custom_imgs)} 张客户图（看图写分镜，跳过 AI 生图）")

    custom_voice = args.voice
    if args.voice_map:
        try:
            custom_voice = json.loads(args.voice_map)
            if not isinstance(custom_voice, dict):
                raise ValueError("--voice-map 须为角色名→voice_id 的 JSON 对象")
        except json.JSONDecodeError as e:
            print(f"❌ --voice-map JSON 解析失败: {e}")
            sys.exit(1)

    char_ref = args.char_ref
    if char_ref and not os.path.isfile(char_ref):
        print(f"❌ --char-ref 指定的图片不存在: {char_ref}")
        sys.exit(1)

    try:
        p = ShortDramaPipeline(
            theme=args.theme,
            num_scenes=(None if args.scenes <= 0 else args.scenes),
            ims_real=args.ims_real, target_qps=args.qps,
            resume_dir=resume_dir,
            confirm_cb=make_cli_confirm() if args.manual else None,
            custom_images=custom_imgs,
            custom_voice=custom_voice,
            char_ref_image=char_ref,
            storyboard=args.storyboard,  # 流水线按路径读取，上面只做加载预检
        )
    except ValueError as e:  # 分镜引用了不存在的图号等，调用模型前拦截
        print(f"❌ {e}")
        sys.exit(1)
    p.run()

    if args.pressure > 0:
        p.tm.pressure_test(duration_s=args.pressure)


if __name__ == "__main__":
    main()
