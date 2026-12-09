"""one-shot 整场试拍：一次调用出多镜头成片，验证镜头是否全部落画、台词是否完整。

剧本与台词从 output/probe_oneshot_scene/draft.json 读取 —— 该目录已被 .gitignore 忽略，
避免台词与人物称谓进入公开仓库。

用法
  .venv/bin/python -u scripts/probe_oneshot_scene.py [分辨率覆盖，如 720P]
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

# 每次运行独立目录（带时间戳）：固定目录名会让多次试拍的产物互相覆盖，
# 且同一目录里混着多个版本的成片/抽帧/日志，分不清哪份属于哪次
OUT = Path(config.PROBES_DIR) / f"oneshot_scene_{datetime.now():%Y%m%d_%H%M%S}"
DRAFT = OUT / "draft.json"
AUDIO_SRC = ROOT / "org_file" / "real_testwan.m4a"
AUDIO = OUT / "voice_ref.mp3"

_PUNCT = "，。！？、；：“”‘’—…,.:;!? \n\t"


def data_uri(path, mime):
    return f"data:{mime};base64," + base64.b64encode(Path(path).read_bytes()).decode()


def norm(text):
    return "".join(ch for ch in text if ch not in _PUNCT)


def prep(draft):
    """素材预处理：按 draft.images 逐张裁剪/降采样为 refN.jpg；音频转 mp3。

    reference_audio 官方仅支持 wav/mp3，m4a 直传实测被拒
    （InvalidParameter: media[1]: Unsupported audio format）。
    """
    OUT.mkdir(parents=True, exist_ok=True)
    refs = []
    for i, item in enumerate(draft["images"], 1):
        dst = OUT / f"ref{i}.jpg"
        # 每次重新生成：refN 与 draft.images 的顺序强绑定，跳过已存在会复用上一版素材
        subprocess.run(["ffmpeg", "-y", "-i", str(ROOT / item["src"]), "-vf", item["vf"],
                        "-q:v", "3", str(dst)], check=True, capture_output=True, timeout=180)
        refs.append(dst)
    if not AUDIO.exists():
        subprocess.run(["ffmpeg", "-y", "-i", str(AUDIO_SRC), "-ac", "1", "-ar", "44100",
                        "-b:a", "128k", str(AUDIO)], check=True, capture_output=True, timeout=180)
    return refs


def main():
    draft = json.loads(DRAFT.read_text(encoding="utf-8"))
    resolution = sys.argv[1] if len(sys.argv) > 1 else draft.get("resolution", "480P")
    refs = prep(draft)

    cli = BailianAsyncClient()
    task_id, model = cli.scene_oneshot(
        draft["prompt"],
        [data_uri(p, "image/jpeg") for p in refs],
        [config.VIDEO_MODEL],
        resolution=resolution, duration=draft["duration"], ratio=draft["ratio"],
        audio=True, return_last_frame=True,
        ref_audio_urls=[data_uri(AUDIO, "audio/mp3")],
    )
    print(f"已提交 model={model} reso={resolution} task_id={task_id}", flush=True)

    t0 = time.time()
    while True:
        info = cli.query_task(task_id)
        if cli.is_terminal(info):
            break
        time.sleep(15)
    out = info.get("output", {})
    status = out.get("task_status")
    print(f"终态={status} 耗时={time.time() - t0:.0f}s", flush=True)
    if status != "SUCCEEDED":
        print("失败详情：", json.dumps(
            {k: out.get(k) for k in ("code", "message")}, ensure_ascii=False), flush=True)
        return

    stamp = time.strftime("%H%M%S")
    film = OUT / f"film_{resolution}_{stamp}.mp4"
    cli.download(out.get("video_url"), str(film))
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries",
         "format=duration:stream=codec_type,width,height,r_frame_rate",
         "-of", "json", str(film)], capture_output=True, text=True, timeout=60)
    print("ffprobe:", " ".join(probe.stdout.split())[:300], flush=True)

    track = OUT / f"film_{resolution}_{stamp}.mp3"
    subprocess.run(["ffmpeg", "-y", "-i", str(film), "-vn", "-ac", "1", "-ar", "16000",
                    str(track)], check=True, capture_output=True, timeout=180)
    heard = asr(str(track))
    print(f"成片 ASR：{heard}", flush=True)
    print(f"整体相似度={similarity(norm(heard), norm(''.join(draft['lines']))):.3f}", flush=True)
    for i, line in enumerate(draft["lines"], 1):
        print(f"  台词{i}（仅信息项：单句比对会被全文撑大分母）="
              f"{similarity(norm(heard), norm(line)):.3f} | {line}", flush=True)

    frames = OUT / f"frames_{resolution}_{stamp}.jpg"
    subprocess.run(["ffmpeg", "-y", "-i", str(film), "-vf", "fps=1/3,scale=320:-1,tile=4x2",
                    "-frames:v", "1", str(frames)], capture_output=True, timeout=120)
    print(f"抽帧：{frames}", flush=True)
    print(f"音轨（听音色）：{track}", flush=True)


if __name__ == "__main__":
    main()
