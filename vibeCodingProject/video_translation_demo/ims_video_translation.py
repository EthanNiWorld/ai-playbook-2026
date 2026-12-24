"""
方案 A：IMS（智能媒体服务）视频翻译 —— 语音级（zh→en）最小调用脚本

链路：上传源视频到 OSS → SubmitVideoTranslationJob（语音级，自动音色复刻 /
音画同步 / 背景音保真）→ 轮询 GetSmartHandleJob → 下载成片与字幕。

与方案 B（百炼 DIY pipeline）对比时，输入为同一个视频文件，输出均不烧录字幕
（字幕文件单独保留，便于检查翻译文本）。

配置（仓库根 .env，全部从环境变量读取，不硬编码）：
  OSS_BUCKET_NAME / OSS_ENDPOINT / oss_AccessKey_ID / oss_AccessKey_key
  Aliyun-AccessKey-ID / Aliyun-AccessKey-Secret   （国内站 RAM，调 ICE）

注意：IMS 要求媒资 OSS region 与 ICE OpenAPI region 一致，脚本从 OSS_ENDPOINT
自动推导 region（如 oss-cn-beijing → ice.cn-beijing.aliyuncs.com）。
面容级翻译仅支持上海/新加坡，本脚本默认语音级（NeedSpeechTranslate=true）。

用法：
  .venv/bin/python ims_video_translation.py <本地视频路径> [--face]
"""
import os
import sys
import json
import time
import logging
import requests
from pathlib import Path

import oss2
from dotenv import load_dotenv
from alibabacloud_tea_openapi.models import Config as OpenApiConfig
from alibabacloud_ice20201109.client import Client as IceClient
from alibabacloud_ice20201109 import models as ice_models

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s", datefmt="%H:%M:%S")
logger = logging.getLogger("ims_video_translation")

PROJECT_DIR = Path(__file__).resolve().parent
load_dotenv(PROJECT_DIR.parent.parent / ".env")  # 仓库根 .env，不覆盖已有环境变量

OUT_DIR = PROJECT_DIR / "output" / "compare"
OSS_PREFIX = "video-translation-demo/"


def _region_from_endpoint(endpoint: str) -> str:
    # oss-cn-beijing.aliyuncs.com → cn-beijing
    host = endpoint.split("//", 1)[-1]
    return host.split(".", 1)[0].removeprefix("oss-")


def build_clients():
    oss_endpoint = os.environ["OSS_ENDPOINT"]
    bucket_name = os.environ["OSS_BUCKET_NAME"]
    region = _region_from_endpoint(oss_endpoint)

    oss_auth = oss2.Auth(os.environ["oss_AccessKey_ID"], os.environ["oss_AccessKey_key"])
    bucket = oss2.Bucket(oss_auth, f"https://{oss_endpoint}", bucket_name)

    ice_config = OpenApiConfig(
        access_key_id=os.environ["Aliyun-AccessKey-ID"],
        access_key_secret=os.environ["Aliyun-AccessKey-Secret"],
        endpoint=f"ice.{region}.aliyuncs.com",
    )
    ice = IceClient(ice_config)
    logger.info(f"region={region}, bucket={bucket_name}, ice=ice.{region}.aliyuncs.com")
    return bucket, bucket_name, oss_endpoint, region, ice


def submit_job(ice, video_oss_url: str, output_oss_url: str, face: bool = False) -> str:
    input_config = {"Type": "Video", "Video": video_oss_url}
    editing_config = {
        "SourceLanguage": "zh",
        "TargetLanguage": "en",
        "TextSource": "ASR",          # 从音轨识别，无画面字幕依赖
        "SubtitleVisible": False,      # 成片不烧录字幕（与方案 B 输出对齐）
        "SupportEditing": True,        # 保留二次修正能力（产出修正用字幕文件）
    }
    if face:
        editing_config["NeedFaceTranslate"] = True
        editing_config["FaceTranslate"] = {}
    else:
        editing_config["NeedSpeechTranslate"] = True
        editing_config["SpeechTranslate"] = {}

    req = ice_models.SubmitVideoTranslationJobRequest(
        input_config=json.dumps(input_config, ensure_ascii=False),
        editing_config=json.dumps(editing_config, ensure_ascii=False),
        output_config=json.dumps({"MediaURL": output_oss_url}),
        title="video-translation-demo A/B compare",
    )
    resp = ice.submit_video_translation_job(req)
    job_id = resp.body.data.job_id
    logger.info(f"任务已提交: job_id={job_id}, mode={'face' if face else 'speech'}")
    return job_id


def poll_job(ice, job_id: str, deadline_s: int = 1500) -> dict:
    """指数退避轮询（5s→10s→20s→封顶30s），完成即返回，不盲等。"""
    t0 = time.time()
    interval = 5
    while True:
        resp = ice.get_smart_handle_job(ice_models.GetSmartHandleJobRequest(job_id=job_id))
        data = resp.body.data
        state = (data.state or "").strip()
        elapsed = time.time() - t0
        logger.info(f"  轮询: state={state}, elapsed={elapsed:.0f}s")
        if state.lower() in ("finished", "success", "succeeded"):
            ai_result = json.loads(data.ai_result) if data.ai_result else {}
            return {"state": state, "ai_result": ai_result, "elapsed_s": elapsed}
        if state.lower() in ("failed", "error", "canceled"):
            raise RuntimeError(f"IMS 任务失败: state={state}, ai_result={data.ai_result}")
        if elapsed > deadline_s:
            raise TimeoutError(f"IMS 任务超时（{deadline_s}s），job_id={job_id}")
        time.sleep(interval)
        interval = min(interval * 2, 30)


def download(url: str, dest: Path, bucket=None) -> bool:
    """先直接 GET（ICE 返回 URL 通常带签名）；失败且同账号 OSS 时用 oss2 签名 URL 兜底。"""
    r = requests.get(url, timeout=120)
    if r.status_code == 200:
        dest.write_bytes(r.content)
        logger.info(f"已下载: {dest} ({len(r.content)} bytes)")
        return True
    if bucket is not None and "aliyuncs.com" in url:
        object_key = url.split(".com/", 1)[-1].split("?", 1)[0]
        signed = bucket.sign_url("GET", object_key, 3600)
        r = requests.get(signed, timeout=120)
        if r.status_code == 200:
            dest.write_bytes(r.content)
            logger.info(f"已下载(签名URL): {dest} ({len(r.content)} bytes)")
            return True
    logger.warning(f"下载失败: HTTP {r.status_code}, url={url[:120]}")
    return False


def main():
    video_path = Path(sys.argv[1]).resolve()
    face = "--face" in sys.argv
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    bucket, bucket_name, oss_endpoint, region, ice = build_clients()

    # 1) 上传源视频
    src_key = f"{OSS_PREFIX}src_{video_path.stem[:40]}.mp4"
    t0 = time.time()
    bucket.put_object_from_file(src_key, str(video_path))
    video_oss_url = f"https://{bucket_name}.{oss_endpoint}/{src_key}"
    logger.info(f"源视频已上传: {src_key} ({time.time()-t0:.1f}s)")

    # 2) 提交 + 轮询
    output_key = f"{OSS_PREFIX}{'A_ims_face' if face else 'A_ims_speech'}_en.mp4"
    output_oss_url = f"https://{bucket_name}.{oss_endpoint}/{output_key}"
    t_submit = time.time()
    job_id = submit_job(ice, video_oss_url, output_oss_url, face=face)
    result = poll_job(ice, job_id)
    ai = result["ai_result"]
    logger.info(f"任务完成，IMS 侧耗时 {result['elapsed_s']:.0f}s")

    # 3) 下载产物（成片 + 字幕 + 纯音频，便于与 B 对比）
    tag = "A_ims_face" if face else "A_ims_speech"
    saved = {}
    media_url = ai.get("MediaURL") or output_oss_url
    if download(media_url, OUT_DIR / f"{tag}_en.mp4", bucket):
        saved["video"] = f"output/compare/{tag}_en.mp4"
    for field, name in [
        ("SpeechTranslatedSubtitleURL", f"{tag}_en.srt"),
        ("OriginalSubtitleURL", f"{tag}_src.srt"),
        ("TranslatedAudioMediaURL", f"{tag}_audio.wav"),
    ]:
        if ai.get(field):
            download(ai[field], OUT_DIR / name, bucket)

    stats = {
        "mode": "face" if face else "speech",
        "region": region,
        "job_id": job_id,
        "ims_elapsed_s": round(result["elapsed_s"], 1),
        "wall_elapsed_s": round(time.time() - t_submit, 1),
        "ai_result_keys": sorted(ai.keys()),
        "saved": saved,
    }
    (OUT_DIR / f"{tag}_stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2))
    logger.info(f"统计: {json.dumps(stats, ensure_ascii=False)}")


if __name__ == "__main__":
    main()
