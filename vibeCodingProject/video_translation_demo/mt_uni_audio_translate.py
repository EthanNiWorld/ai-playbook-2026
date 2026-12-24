"""
qwen-mt-uni 音频翻译实测脚本（留作官方修复后的复测模板）

【2026-12-24 实测结论：音频直译当前不可用】
- qwen-mt-uni 仅华北2（北京）部署：新加坡 workspace 报 Model not exist，
  国际站账号（含其北京 workspace）报 AccessDenied: please use API-Key for current site；
  国内站 DASHSCOPE_API_KEY_CN_TEST 可正常受理。
- 音频翻译在内部 voice.create_voice（声音复刻）阶段对所有外部音频 URL 均返回
  BadRequest.InputDownloadFailed: illegal audio url，同步/异步均复现，已排除：
  自有 OSS 签名 URL（V1/V4/http）、新建公共读 bucket 裸 URL（wav/mp3）、
  百炼临时存储 URL（http 403 / oss:// scheme 不支持）、官方文档示例音频 URL。
  → 非 URL 形式问题，是 voice.create_voice 子服务当前不对外部 URL 开放（或服务端缺陷）。
- 音频输入定价 400 元/百万 token（仅北京）。

脚本链路（待官方修复后可直接复测）：上传音频获取公共 HTTP URL →
POST {workspace}/api/v1/services/aigc/multimodal-generation/generation
（model=qwen-mt-uni, input.fileUrl, source_lang=zh, target_lang=en）
→ output.Data.TranslatedFileUrl 下载译后 mp3 → 合成视频。
注意：fileUrl 不能含中文；私有 OSS 裸 URL 会下载 403，需公共可读 URL。

用法：
  .venv/bin/python mt_uni_audio_translate.py <本地音频路径(wav/mp3)> [--video 原视频路径]
"""
import os
import sys
import json
import time
import logging
import subprocess
import requests
from pathlib import Path

from dotenv import load_dotenv

PROJECT_DIR = Path(__file__).resolve().parent
load_dotenv(PROJECT_DIR.parent.parent / ".env")
OUT_DIR = PROJECT_DIR / "output" / "compare"

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s", datefmt="%H:%M:%S")
logger = logging.getLogger("mt_uni")

# (key_env, url_env)；url_env 为 None 时用国内站标准域名 dashscope.aliyuncs.com
# 2026-12-24 实测：SG workspace 报 Model not exist（国际站未部署）；
# INTL_BJ_TEST（国际站账号北京 workspace）报 AccessDenied: please use API-Key for current site
# → qwen-mt-uni 需国内站账号 Key，优先尝试国内站 workspace / 标准域名
REGIONS = [
    ("DASHSCOPE_API_KEY_CN", "DASHSCOPE_API_KEY_CN_url"),
    ("DASHSCOPE_API_KEY_CN_TEST", "DASHSCOPE_API_KEY_CN_URL"),
    ("DASHSCOPE_API_KEY_CN", None),
    ("DASHSCOPE_API_KEY_CN_TEST", None),
    ("DASHSCOPE_API_KEY_INTL_SG_TEST", "DASHSCOPE_API_KEY_INTL_SG_TEST_URL"),
    ("DASHSCOPE_API_KEY_INTL_BJ_TEST", "DASHSCOPE_API_KEY_INTL_BJ_TEST_URL"),
]


def upload_and_sign(audio_path: str) -> str:
    """走百炼临时存储上传（dashscope-instant 公共 bucket），返回无签名 query 的 HTTP URL。

    实测（2026-12-24）：自有 OSS bucket 私有且禁止公共 ACL，裸 URL 服务端下载 403；
    签名 URL 则被 mt-uni 内部 voice.create_voice 子服务判为 illegal audio url（带 query 被拒）。
    百炼临时存储的 HTTP URL 无 query 且公共可读，是当前唯一可行托管方式。
    """
    api_key = os.environ["DASHSCOPE_API_KEY_CN_TEST"]
    ws = os.environ["DASHSCOPE_API_KEY_CN_URL"]
    host = ws.split("//", 1)[-1].split("/", 1)[0]
    api_v1 = f"https://{host}/api/v1"

    policy = None
    for model in ("qwen-mt-uni", "qwen-audio-3.1-asr-flash"):  # 上传与模型绑定，失败换模型重试
        resp = requests.get(
            f"{api_v1}/uploads",
            headers={"Authorization": f"Bearer {api_key}"},
            params={"action": "getPolicy", "model": model}, timeout=60,
        )
        if resp.status_code == 200:
            policy = resp.json()["data"]
            break
        logger.warning(f"getPolicy({model}) 失败: {resp.status_code}，换模型重试")
    if not policy:
        raise RuntimeError("获取百炼上传凭证失败")

    object_key = f"{policy['upload_dir']}/mtuni_src.wav"
    with open(audio_path, "rb") as f:
        files = {
            "OSSAccessKeyId": (None, policy["oss_access_key_id"]),
            "Signature": (None, policy["signature"]),
            "policy": (None, policy["policy"]),
            "x-oss-object-acl": (None, policy["x_oss_object_acl"]),
            "x-oss-forbid-overwrite": (None, policy["x_oss_forbid_overwrite"]),
            "key": (None, object_key),
            "success_action_status": (None, "200"),
            "file": ("mtuni_src.wav", f),
        }
        up = requests.post(policy["upload_host"], files=files, timeout=300)
    if up.status_code != 200:
        raise RuntimeError(f"百炼临时存储上传失败: {up.status_code} {up.text[:200]}")

    url = f"{policy['upload_host']}/{object_key}"
    r = requests.get(url, timeout=60)
    r.raise_for_status()
    logger.info(f"源音频已上传百炼临时存储(本地校验 {r.status_code}): {url.split('?')[0][-60:]}")
    return url


def translate(file_url: str) -> dict:
    """依次尝试各 workspace，同步调用；返回含耗时与 region 的结果。"""
    last_err = None
    for key_env, url_env in REGIONS:
        api_key = os.environ.get(key_env)
        if not api_key:
            continue
        ws_url = os.environ.get(url_env, "") if url_env else ""
        host = ws_url.split("//", 1)[-1].split("/", 1)[0] if ws_url else "dashscope.aliyuncs.com"
        endpoint = f"https://{host}/api/v1/services/aigc/multimodal-generation/generation"
        payload = {
            "model": "qwen-mt-uni",
            "input": {
                "fileUrl": file_url,
                "source_lang": "zh",
                "target_lang": "en",
                "ext": {"format_hint": "wav"},  # 显式声明音频格式（URL 无可识别后缀时兜底）
            },
        }
        t0 = time.time()
        try:
            r = requests.post(
                endpoint,
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json=payload, timeout=600,
            )
            body = r.json()
            if "code" in body:  # 同步模式顶层 code = 失败
                raise RuntimeError(f"{body['code']}: {body.get('message', '')[:200]}")
            out = body.get("output", {})
            data = out.get("Data", {})
            if not data.get("TranslatedFileUrl"):
                raise RuntimeError(f"无 TranslatedFileUrl: {json.dumps(body, ensure_ascii=False)[:300]}")
            return {
                "region_host": host,
                "elapsed_s": round(time.time() - t0, 1),
                "file_type": data.get("FileType"),
                "translated_url": data["TranslatedFileUrl"],
                "usage": body.get("usage", {}),
            }
        except Exception as e:
            last_err = e
            logger.warning(f"{key_env} 调用失败: {str(e)[:200]}，尝试下一 workspace")
    raise RuntimeError(f"所有 workspace 均失败，最后错误: {last_err}")


def main():
    audio_path = sys.argv[1]
    video_path = None
    if "--video" in sys.argv:
        video_path = sys.argv[sys.argv.index("--video") + 1]
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    file_url = upload_and_sign(audio_path)
    result = translate(file_url)
    logger.info(f"翻译完成: {result['elapsed_s']}s, FileType={result['file_type']}, usage={result['usage']}")

    # 下载译后音频
    mp3_path = OUT_DIR / "C_mtuni_en.mp3"
    r = requests.get(result["translated_url"], timeout=120)
    r.raise_for_status()
    mp3_path.write_bytes(r.content)
    logger.info(f"译后音频: {mp3_path} ({len(r.content)} bytes)")

    stats = {k: v for k, v in result.items() if k != "translated_url"}
    stats["output_audio"] = "output/compare/C_mtuni_en.mp3"

    # 可选：合成到原视频（整段替换音轨，与 v1 同策略，仅作效果对照）
    if video_path:
        out_video = OUT_DIR / "C_mtuni_en.mp4"
        subprocess.run([
            "ffmpeg", "-i", video_path, "-i", str(mp3_path),
            "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac",
            "-shortest", "-y", str(out_video),
        ], capture_output=True, check=True)
        stats["output_video"] = "output/compare/C_mtuni_en.mp4"
        logger.info(f"合成视频: {out_video}")

    (OUT_DIR / "C_mtuni_stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2))
    logger.info(f"统计: {json.dumps(stats, ensure_ascii=False)}")


if __name__ == "__main__":
    main()
