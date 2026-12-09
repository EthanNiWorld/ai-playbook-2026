"""判别实验：happywan-prime 的 reference_audio 是「音色参考」还是「语音内容驱动」。

同时验证素人真人照片作 reference_image 是否触发内容安全拦截（FaceDetectionSuspect）。

判据
  A 任务终态：SUCCEEDED = 素人照片未被拦；FAILED 且 code=FaceDetectionSuspect = 被拦
  B 成片 ASR 与剧本台词相似度 >> 与音频样本原文相似度 → 台词优先，音色参考可用，
    不需要先复刻音色；反之 → 内容驱动，必须 voice-enrollment 复刻后 TTS 合成台词

用法
  .venv/bin/python -u scripts/probe_voice_ref.py
"""
import base64
import json
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import config  # noqa: E402
from bailian_client import BailianAsyncClient  # noqa: E402
from qa_dubbing import asr, similarity  # noqa: E402

# 每次运行独立目录（带时间戳），固定目录名会让多次探测的产物互相覆盖
OUT = Path(config.PROBES_DIR) / f"voice_ref_{datetime.now():%Y%m%d_%H%M%S}"
IMG = OUT / "lead.jpg"
AUDIO_SRC = ROOT / "org_file" / "real_testwan.m4a"
# 官方 reference_audio 仅支持 wav/mp3：m4a 直传实测被拒
# （InvalidParameter: media[1]: Unsupported audio format），故先转码
AUDIO = OUT / "voice_ref.mp3"
LINE = "各位朋友，欢迎来南京大厂嘉悦酒店做客！来，一起举杯！"

PROMPT = (
    "以图1为唯一角色锚定，人物的面容、黑框眼镜、短寸头、灰绿色 polo 衫（左胸有盾形徽标）"
    "全程严格一致；场景为酒店包间，暖色顶灯，背景墙是玉兰花鸟壁画，圆桌上摆着菜盘与黄酒瓶。"
    "镜头1：中景，图1中的男士站在圆桌右侧，右手举透明小酒杯面向镜头，笑容热情，开口说话，"
    "口型与台词逐字同步，他说：“" + LINE + "”（热情爽朗，语速适中，尾音上扬带笑）。"
    "音频1只提供音色参考，请用音频1的声音说出上面这句台词，不要朗读音频1本身的内容。"
)

_PUNCT = "，。！？、；：“”‘’—…,.:;!? \n\t"


def data_uri(path, mime):
    return f"data:{mime};base64," + base64.b64encode(Path(path).read_bytes()).decode()


def norm(text):
    return "".join(ch for ch in text if ch not in _PUNCT)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    if not AUDIO.exists():
        subprocess.run(["ffmpeg", "-y", "-i", str(AUDIO_SRC), "-ac", "1", "-ar", "44100",
                        "-b:a", "128k", str(AUDIO)], check=True, capture_output=True, timeout=120)
    cli = BailianAsyncClient()
    task_id, model = cli.scene_oneshot(
        PROMPT,
        [data_uri(IMG, "image/jpeg")],
        [config.VIDEO_MODEL],
        resolution="480P", duration=8, ratio="3:4", audio=True,
        return_last_frame=True,
        ref_audio_urls=[data_uri(AUDIO, "audio/mp3")],
    )
    print(f"已提交 model={model} task_id={task_id}", flush=True)

    t0 = time.time()
    while True:
        info = cli.query_task(task_id)
        if cli.is_terminal(info):
            break
        time.sleep(10)
    out = info.get("output", {})
    status = out.get("task_status")
    print(f"终态={status} 耗时={time.time() - t0:.0f}s", flush=True)
    if status != "SUCCEEDED":
        print("判据A：任务失败 →", json.dumps(
            {k: out.get(k) for k in ("code", "message")}, ensure_ascii=False), flush=True)
        return

    film = OUT / "film.mp4"
    cli.download(out.get("video_url"), str(film))
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries",
         "format=duration:stream=codec_type,width,height,r_frame_rate",
         "-of", "json", str(film)], capture_output=True, text=True, timeout=60)
    print("ffprobe:", probe.stdout.replace("\n", " ")[:400], flush=True)

    track = OUT / "film_audio.mp3"
    subprocess.run(["ffmpeg", "-y", "-i", str(film), "-vn", "-ac", "1", "-ar", "16000",
                    str(track)], check=True, capture_output=True, timeout=120)
    heard = asr(str(track))
    ref_text = asr(str(AUDIO))
    sim_line = similarity(norm(heard), norm(LINE))
    sim_ref = similarity(norm(heard), norm(ref_text))
    print(f"判据A：SUCCEEDED → 素人照片未被内容安全拦截", flush=True)
    print(f"成片 ASR：{heard}", flush=True)
    print(f"判据B：与剧本台词相似度={sim_line:.3f} | 与音频样本原文相似度={sim_ref:.3f}",
          flush=True)
    print("结论：" + ("台词优先，reference_audio 可作音色参考"
                     if sim_line > sim_ref else "内容驱动，必须先复刻音色再 TTS"), flush=True)

    subprocess.run(["ffmpeg", "-y", "-i", str(film), "-vf", "fps=0.5,scale=320:-1,tile=4x1",
                    "-frames:v", "1", str(OUT / "frames.jpg")], capture_output=True, timeout=60)
    print(f"抽帧已存：{OUT / 'frames.jpg'}", flush=True)


if __name__ == "__main__":
    main()
