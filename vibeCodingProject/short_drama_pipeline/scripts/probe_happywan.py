"""探测 happywan-prime 在流水线三条视频链路上的可调性（2026-12-08 切换默认模型前实测）。

官方文档（help.aliyun.com/zh/model-studio/happywan-video-generation-api-reference）口径：
- HappyWan 是 All-in-One，与 wan3.0 同为 input.media 格式，素材指代「图1/音频1/视频1」；
  新增 parameters.reference_task_type（auto/reference/edit/extend）
- 首帧生视频：type=first_frame，reference_task_type=auto（图像支持 Base64 data URI）
- 参考生视频：reference_image + reference_audio 可组合，reference_task_type=reference
- 视频编辑：type=reference_video（仅公网 URL），reference_task_type=edit，
  ratio=adaptive + duration=-1；输出可能比原片短约 0.2 秒；输入视频按秒计费
- 默认输出 24fps（wan3.0 为 30fps），duration 取值 [2, 45]

探测项（全部走 bailian_client 正式链路，与流水线同一路由）：
  A. 首帧图生视频（data URI 首帧，480P）→ 校验实际时长、分辨率、帧率
  B. 口型语音带入（reference_image + reference_audio，480P）→ ASR 回验台词
  C. 视频编辑（A 的产物公网 URL，720P）→ 校验时长/分辨率保持
对比基线：wan3.0-video-prime（首帧 480P/5s 约 45-90s、口型 91s、编辑 60-80s）

用法：.venv/bin/python -u scripts/probe_happywan.py [时长秒数，默认 8]
       duration 默认取 8：首轮实测 duration=5 在 happywan-prime 上同样命中平台
       「<8s 档位输出 2s」问题（usage.duration=2.0），与 wan3.0 一致，流水线已规整为 8
产物：output/probe_happywan_<时间戳>/*.mp4（output/ 已被 .gitignore 忽略）
"""
import os
import sys
import json
import subprocess
import time
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config
from bailian_client import BailianAsyncClient
from llm_client import Qwen4MaxClient

sys.path.insert(0, os.path.join(config.PROJECT_DIR, "scripts"))

MODEL = "happywan-prime"
DUR = int(sys.argv[1]) if len(sys.argv) > 1 else 8
LINE = "重庆的辣装进行李箱，下一站，马来西亚！"
LIPSYNC_PROMPT = "一位年轻女士面对镜头说话，头部与肩膀自然微动，竖构图，写实风格"
EDIT_PROMPT = "把背景替换为雨夜霓虹街头，人物与动作保持不变"
STILL = os.path.join(config.PROJECT_DIR, "org_file", "female_lead_tina.png")


def probe(path):
    """ffprobe 取 (时长s, 宽x高, 帧率)；失败返回 None。"""
    try:
        r = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "v:0",
             "-show_entries", "stream=width,height,r_frame_rate:format=duration",
             "-of", "json", path], capture_output=True, text=True, timeout=30)
        st = json.loads(r.stdout)["streams"][0]
        fmt = json.loads(r.stdout)["format"]
        return float(fmt["duration"]), f"{st['width']}x{st['height']}", st["r_frame_rate"]
    except (ValueError, KeyError, IndexError, subprocess.SubprocessError, OSError):
        return None


def wait(gen, label, task_id, max_wait=900):
    """轮询到终态，返回 (耗时s, 状态, 产物 URL)。"""
    t0 = time.time()
    while True:
        info = gen.query_task(task_id)
        st = info.get("output", {}).get("task_status")
        if st in ("SUCCEEDED", "FAILED", "CANCELED", "UNKNOWN"):
            break
        if time.time() - t0 > max_wait:
            print(f"[{label}] ⏱️ 超过 {max_wait}s 未完成")
            return (time.time() - t0, "TIMEOUT", None)
        time.sleep(15)
    out = info.get("output", {})
    msg = out.get("message") or info.get("message", "")
    print(f"[{label}] 终态 {st}（{time.time() - t0:.0f}s）{str(msg)[:160]}")
    if st == "SUCCEEDED":
        print(f"[{label}] usage: {json.dumps(info.get('usage', {}), ensure_ascii=False)}")
    return (time.time() - t0, st, out.get("video_url"))


def save(gen, label, url, out_dir):
    local = os.path.join(out_dir, f"{label}.mp4")
    gen.download(url, local)
    print(f"[{label}] 产物: {local}  规格: {probe(local)}")
    return local


def main():
    if not config.check_credentials():
        sys.exit(1)
    out_dir = os.path.join(config.OUTPUT_DIR, f"probe_happywan_{datetime.now():%Y%m%d_%H%M%S}")
    os.makedirs(out_dir, exist_ok=True)
    gen = BailianAsyncClient()

    # A. 首帧图生视频（data URI 首帧，与客户图库模式同一通道）
    b64, mime = Qwen4MaxClient()._encode_image(STILL)
    still_uri = f"data:{mime};base64,{b64}"
    task_id, model = gen.image2video(
        "女主角微笑着向镜头挥手，动作轻微", still_uri, [MODEL], resolution="480P", duration=DUR)
    print(f"[A first_frame] 已提交（{model} {DUR}s task={task_id[:18]}…）")
    dt, st, url_a = wait(gen, "A first_frame", task_id)
    if st != "SUCCEEDED" or not url_a:
        print("A 失败，后续探测无素材，终止")
        sys.exit(2)
    save(gen, "first_frame", url_a, out_dir)

    # B. 口型语音带入（reference_image + reference_audio，TTS 公网 URL）
    from make_dubbed_final import synth
    from qa_dubbing import asr, similarity
    audio_url = synth(LINE, "兴奋俏皮", os.path.join(out_dir, "voice.mp3"), voice=None)
    task_id, model = gen.lipsync2video(
        LIPSYNC_PROMPT, still_uri, audio_url, [MODEL], resolution="480P", duration=DUR)
    print(f"[B lipsync] 已提交（{model} task={task_id[:18]}…）")
    dt_b, st_b, url_b = wait(gen, "B lipsync", task_id)
    if st_b == "SUCCEEDED" and url_b:
        local_b = save(gen, "lipsync", url_b, out_dir)
        try:
            print(f"[B lipsync] ASR 相似度: {similarity(asr(local_b), LINE):.0%}")
        except Exception as e:
            print(f"[B lipsync] ASR 回验跳过: {type(e).__name__}: {e}")

    # C. 视频编辑（reference_video 公网 URL，输入视频按秒计费）
    task_id, model = gen.video_edit(EDIT_PROMPT, url_a, [MODEL], resolution="720P")
    print(f"[C edit] 已提交（{model} task={task_id[:18]}…）")
    dt_c, st_c, url_c = wait(gen, "C edit", task_id)
    if st_c == "SUCCEEDED" and url_c:
        save(gen, "edit", url_c, out_dir)

    print("\n探测完成。产物目录:", out_dir)


if __name__ == "__main__":
    main()
