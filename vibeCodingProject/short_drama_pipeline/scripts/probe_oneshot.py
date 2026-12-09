"""探测整场一镜（one-shot per scene）在 happywan-prime 上的参数可调性与真实耗时。

与 probe_happywan.py 的分工：那条验证 legacy 三链路（首帧 / 口型 / 编辑），
本脚本验证 one-shot 主流程实际用到的参数组合——多参考图 + 场景级长时长 +
原生台词音频 + 尾帧回传，并给出与 legacy 基线的耗时对照。

探测项（全部走 bailian_client.scene_oneshot，与流水线同一路由，不绕过正式链路）：
  A. 目标档：2 张 reference_image、ratio=3:4、audio=true、return_last_frame=true、场景级时长
  B. 480P 对照：同 prompt 同参数仅降档，用于给出「若要极致提速」的实测依据
  C. 可选 --long：45s 上限，验证 duration=45 是否被接受、usage.duration 是否为 45

legacy 基线（2026-12-08 实测，见 README 关键要点）：480P/8s 首帧约 60s/镜头，
双 take + 生成式编辑约 181s/条。

用法：.venv/bin/python -u scripts/probe_oneshot.py [--ref a.png b.png] [--reso 720P] [--dur 16] [--long] [--skip-480]
产物：output/probe_oneshot_<时间戳>/{*.mp4,ref_*.png,last_frame_*.jpg,audio_*.mp3,results.json}
（output/ 已被 .gitignore 忽略）

参考图：默认用 qwen-image 现生成 2 张（图1 角色锚定 / 图2 场景道具），与 one-shot
主流程的 AI 生图模式同口径；也可用 --ref 指定自己的合规素材。
不可拿 org_file 下的真人照片做参考图：2026-12-09 实测，带百科水印的公众人物
标准照会被内容安全拦截（FaceDetectionSuspect，提交后约 16s 返回 FAILED）。
"""
import argparse
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config
from bailian_client import BailianAsyncClient
from llm_client import Qwen4MaxClient

sys.path.insert(0, os.path.join(config.PROJECT_DIR, "scripts"))

MODEL = "happywan-prime"  # 探测固定单模型，避免降级链掩盖参数不被接受的问题
LINE = "重庆的辣装进行李箱，下一站，马来西亚！"
SCENE_PROMPT = (
    "镜头1（全景）：图1中的年轻女士站在图2所示的行李箱旁，把一罐辣椒酱放进箱子，镜头缓慢推近；"
    "镜头2（中景）：她拉上行李箱拉链，抬头看向镜头；"
    f"镜头3（近景）：她笑着说：\"{LINE}\"（语气：兴奋俏皮，语速稍快）；"
    "人物面容、发型与服饰全程与图1保持一致，全片同一人物不得变脸；"
    "台词语音由视频模型原生生成，口型与语音逐字同步"
)


def gen_refs(gen, out_dir):
    """用 qwen-image 生成 2 张参考图（AI 生图，规避真人肖像触发 FaceDetectionSuspect）。

    与 one-shot 主流程同口径：图1 角色锚定图（1024*1024，与 pipeline 的 char_ref 一致），
    图2 场景/道具参考图（3:4）。两张并行提交。"""
    jobs = [
        ("ref_1", "1024*1024",
         "竖构图写实照片风格：一位二十多岁的东亚年轻女士正面半身像，黑色长直发，"
         "米色针织开衫，淡妆微笑，背景为纯色浅灰影棚，柔和自然光，五官清晰"),
        ("ref_2", "1728*2368",
         "竖构图写实照片风格：一只打开的米白色行李箱放在木地板上，箱内整齐码放衣物"
         "与两罐红色辣椒酱，背景为明亮的客厅一角，自然光，画面中无人物"),
    ]
    models = [config.IMAGE_MODEL] + config.IMAGE_MODEL_FALLBACKS
    paths = [None] * len(jobs)
    with ThreadPoolExecutor(max_workers=len(jobs)) as ex:
        futs = {ex.submit(gen.text2image, p, models, size=s): i
                for i, (_, s, p) in enumerate(jobs)}
        for fut, i in futs.items():
            url, model = fut.result()
            path = os.path.join(out_dir, f"{jobs[i][0]}.png")
            gen.download(url, path)
            paths[i] = path
            print(f"参考图{i + 1} 已生成（{model}）→ {os.path.basename(path)}", flush=True)
    return paths


def to_data_uris(paths):
    client = Qwen4MaxClient()
    uris = []
    for p in paths:
        b64, mime = client._encode_image(p)
        uris.append(f"data:{mime};base64,{b64}")
    return uris


def probe(path):
    """ffprobe 取 (时长s, 宽x高, 帧率)；失败返回 None。"""
    try:
        r = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "v:0",
             "-show_entries", "stream=width,height,r_frame_rate:format=duration",
             "-of", "json", path], capture_output=True, text=True, timeout=30)
        data = json.loads(r.stdout)
        st, fmt = data["streams"][0], data["format"]
        return float(fmt["duration"]), st["width"], st["height"], st["r_frame_rate"]
    except (ValueError, KeyError, IndexError, subprocess.SubprocessError, OSError):
        return None


def classify_tier(w, h):
    """按像素预算反推实际档位（分辨率是像素预算而非固定宽高，见 alibaba-ai-hub/maas/happywan.md）。

    3:4 实测：480P=560×752≈42 万，720P=834×1112≈93 万，1080P=1248×1664≈208 万。"""
    px = w * h
    if px < 600_000:
        return "480P"
    if px < 1_400_000:
        return "720P"
    return "1080P"


def extract_audio(video, out_mp3):
    """抽音轨为 16k 单声道 mp3——qa_dubbing.asr 按扩展名映射 format，直接传 mp4 会回退失败。"""
    subprocess.run(["ffmpeg", "-y", "-i", video, "-vn", "-ac", "1", "-ar", "16000", out_mp3],
                   capture_output=True, check=True, timeout=300)
    return out_mp3


def poll_all(gen, pending, max_wait=1500, interval=15):
    """并行轮询多个任务到终态，返回 {label: (耗时s, 状态, task_info)}。"""
    t0 = time.time()
    result = {}
    while pending:
        for label, rec in list(pending.items()):
            info = gen.query_task(rec["task_id"])
            st = info.get("output", {}).get("task_status")
            if st in ("SUCCEEDED", "FAILED", "CANCELED", "UNKNOWN"):
                result[label] = (time.time() - rec["t0"], st, info)
                pending.pop(label)
                print(f"[{label}] 终态 {st}（{result[label][0]:.0f}s）"
                      f"{str(info.get('output', {}).get('message') or '')[:160]}", flush=True)
        if not pending:
            break
        if time.time() - t0 > max_wait:
            for label, rec in pending.items():
                result[label] = (time.time() - rec["t0"], "TIMEOUT", {})
            print(f"⏱️ 超过 {max_wait}s 未完成，剩余 {list(pending)}", flush=True)
            break
        time.sleep(interval)
    return result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reso", default=config.ONESHOT_RESOLUTION, help="目标档位（默认取 config.ONESHOT_RESOLUTION）")
    ap.add_argument("--dur", type=int, default=16, help="场景级时长秒数（8-45）")
    ap.add_argument("--long", action="store_true", help="追加 45s 上限探测")
    ap.add_argument("--skip-480", action="store_true", help="跳过 480P 对照（省费用）")
    ap.add_argument("--ref", nargs="*", default=None,
                    help="指定本地参考图（按顺序作为图1、图2…）；缺省则用 qwen-image 现生成")
    args = ap.parse_args()

    if not config.check_credentials():
        sys.exit(1)
    out_dir = os.path.join(config.PROBES_DIR, f"oneshot_{datetime.now():%Y%m%d_%H%M%S}")
    os.makedirs(out_dir, exist_ok=True)
    gen = BailianAsyncClient()

    if args.ref:
        ref_paths = [os.path.abspath(p) for p in args.ref]
        missing = [p for p in ref_paths if not os.path.isfile(p)]
        if missing:
            print(f"❌ 参考图不存在: {missing}")
            sys.exit(1)
    else:
        print("生成参考图（qwen-image，规避真人肖像内容安全拦截）…", flush=True)
        ref_paths = gen_refs(gen, out_dir)
    ref_uris = to_data_uris(ref_paths)
    print(f"参考图 {len(ref_uris)} 张：{[os.path.basename(p) for p in ref_paths]}", flush=True)

    plan = [("A_target", args.reso, args.dur)]
    if not args.skip_480 and args.reso != "480P":
        plan.append(("B_480p", "480P", args.dur))
    if args.long:
        plan.append(("C_45s", args.reso, config.ONESHOT_MAX_DURATION))

    pending = {}
    for label, reso, dur in plan:
        t0 = time.time()
        try:
            task_id, model = gen.scene_oneshot(
                SCENE_PROMPT, ref_uris, [MODEL], resolution=reso, duration=dur,
                ratio=config.ONESHOT_RATIO, audio=config.ONESHOT_AUDIO,
                return_last_frame=config.ONESHOT_RETURN_LAST_FRAME)
        except Exception as e:
            print(f"[{label}] ❌ 提交失败（{reso}/{dur}s）：{type(e).__name__}: {str(e)[:300]}", flush=True)
            continue
        pending[label] = {"task_id": task_id, "t0": t0, "reso": reso, "dur": dur, "model": model}
        print(f"[{label}] 已提交（{model} {reso}/{dur}s 提交耗时 {time.time() - t0:.1f}s "
              f"task={task_id[:18]}…）", flush=True)

    if not pending:
        print("无任务提交成功，终止")
        sys.exit(2)

    results = poll_all(gen, pending)
    summary = []
    for label, (dt, st, info) in results.items():
        rec = {"label": label, "status": st, "elapsed_s": round(dt, 1)}
        out = info.get("output", {})
        rec["usage"] = info.get("usage", {})
        msg = str(out.get("message") or "")
        if "FaceDetectionSuspect" in msg:
            rec["note"] = "参考图触发人脸/公众人物拦截，需换 AI 生成图或合规素材"
            print(f"[{label}] ⚠️ 内容安全拦截：{msg[:200]}", flush=True)
        url = out.get("video_url")
        if st == "SUCCEEDED" and url:
            local = os.path.join(out_dir, f"{label}.mp4")
            gen.download(url, local)
            spec = probe(local)
            if spec:
                d, w, h, fps = spec
                rec.update({"file": os.path.basename(local), "duration_s": round(d, 2),
                            "size": f"{w}x{h}", "fps": fps,
                            "tier_actual": classify_tier(w, h),
                            "tier_requested": pending_meta(label, plan)[0],
                            "ratio_actual": round(w / h, 3)})
                print(f"[{label}] 规格 {w}x{h}（{rec['tier_actual']}）{fps} {d:.2f}s", flush=True)
            lf = gen.extract_last_frame_url(info)
            if lf:
                lf_local = os.path.join(out_dir, f"last_frame_{label}.jpg")
                try:
                    gen.download(lf, lf_local)
                    rec["last_frame"] = os.path.basename(lf_local)
                except Exception as e:
                    rec["last_frame"] = f"<下载失败 {type(e).__name__}>"
            else:
                rec["last_frame"] = "<未返回 last_frame_url>"
            try:
                from qa_dubbing import asr, similarity
                mp3 = extract_audio(local, os.path.join(out_dir, f"audio_{label}.mp3"))
                rec["asr_similarity"] = round(similarity(asr(mp3), LINE), 3)
                print(f"[{label}] 原生台词 ASR 相似度 {rec['asr_similarity']:.0%}", flush=True)
            except Exception as e:
                rec["asr_similarity"] = f"<跳过 {type(e).__name__}: {e}>"
        summary.append(rec)

    summary.sort(key=lambda r: r["label"])
    with open(os.path.join(out_dir, "results.json"), "w", encoding="utf-8") as f:
        json.dump({"prompt": SCENE_PROMPT, "refs": [os.path.basename(p) for p in ref_paths],
                   "line": LINE, "tasks": summary}, f, ensure_ascii=False, indent=2)

    print("\n== 探测汇总 ==")
    for r in summary:
        print(f"  {r['label']:10s} {r['status']:10s} {r['elapsed_s']:>6.0f}s  "
              f"{r.get('size', '-'):>10s}  {r.get('tier_actual', '-'):>6s}"
              f"（请求 {r.get('tier_requested', '-')}）  "
              f"ASR {r.get('asr_similarity', '-')}  尾帧 {r.get('last_frame', '-')}")
    print("产物目录:", out_dir)


def pending_meta(label, plan):
    for lb, reso, dur in plan:
        if lb == label:
            return reso, dur
    return "-", "-"


if __name__ == "__main__":
    main()
