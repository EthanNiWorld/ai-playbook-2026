"""HappyWan All-in-One 图生视频（首帧驱动）最小可用示例。

用法：
    python happywan_i2v_dance.py <本地首帧图片路径> [提示词] [成片保存路径]

要点（2026-12-08 实测）：
1. All-in-One 系（happywan / wan3.0-video）首帧必须走 input.media + type=first_frame，
   传老格式 input.images 会被静默忽略，退化成纯文生视频且 duration 不生效；
2. 首帧支持 Base64 data URI，不必先传 OSS（省掉公网 URL 依赖）；
3. duration < 8 会命中平台「输出 2s」问题，本脚本把下限钉在 8；
4. 万相输出 24fps（wan3.0/wan2.7 为 30fps），拼接素材时注意帧率不一致；
5. 任务查询接口不能带 X-DashScope-Async: enable，否则 403。
"""
import base64
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[3]
load_dotenv(REPO_ROOT / ".env")

BASE_URL = "https://dashscope-intl.aliyuncs.com/api/v1"
# 北京地域替换为：https://dashscope.aliyuncs.com/api/v1
API_KEY = os.getenv("DASHSCOPE_API_KEY_SCG_Spicy")
if not API_KEY:
    raise SystemExit("请设置 DASHSCOPE_API_KEY_SCG_Spicy 环境变量")

MODEL = "happywan-prime"
RESOLUTION = "720P"
DURATION = 8  # <8 会命中平台 2s 档位问题
POLL_INTERVAL = 20

# 原图是坐姿（手托腮），起身站立类大位移动作容易变形，
# 这里用「坐姿轻快舞动」口径，动作幅度小、稳定性好
DEFAULT_PROMPT = (
    "画面中的年轻女性放下托腮的手，随着音乐轻快地摆动身体跳起舞来，"
    "抬起手臂优雅舞动，面带微笑看向镜头，动作自然流畅连贯，"
    "镜头平稳固定机位，暖色灯光，蛋糕烛光摇曳，背景轻微虚化。")

DISABLE_INSPECTION_HEADERS = {
     'X-DashScope-DataInspection': '{"input":"disable", "output":"disable"}'
 }
def to_data_uri(image_path: str) -> str:
    """本地图片转 Base64 data URI（首帧通道支持，无需公网 URL）。"""
    suffix = Path(image_path).suffix.lower().lstrip(".")
    mime = "image/jpeg" if suffix in ("jpg", "jpeg") else f"image/{suffix}"
    payload = base64.b64encode(Path(image_path).read_bytes()).decode()
    return f"data:{mime};base64,{payload}"


def request_json(url: str, payload: dict | None = None, async_task: bool = False) -> dict:
    headers = {"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"}
    if async_task:
        headers["X-DashScope-Async"] = "enable"
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, headers=headers, method="POST" if data else "GET")
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code}: {e.read().decode()[:500]}") from None


def main() -> None:
    if len(sys.argv) < 2:
        raise SystemExit("用法: python happywan_i2v_dance.py <首帧图片路径> [提示词]")
    image_path = sys.argv[1]
    prompt = sys.argv[2] if len(sys.argv) > 2 else DEFAULT_PROMPT

    print("正在提交图生视频任务...")
    body = {
        "model": MODEL,
        "input": {
            "prompt": prompt,
            "media": [{"type": "first_frame", "url": to_data_uri(image_path)}],
        },
        "parameters": {
            "resolution": RESOLUTION,
            "duration": DURATION,
            "ratio": "adaptive",
            "reference_task_type": "auto",
            "prompt_extend": True,
            "watermark": False,
            "seed": 12345,
            # 2026-12-08 停用：不传 X-DashScope-DataInspection，走平台默认内容安全检测
            # "headers": DISABLE_INSPECTION_HEADERS,
        },
    }
    rsp = request_json(f"{BASE_URL}/services/aigc/video-generation/video-synthesis", body, async_task=True)
    task_id = (rsp.get("output") or {}).get("task_id")
    if not task_id:
        raise SystemExit(f"提交失败: {json.dumps(rsp, ensure_ascii=False)}")
    print(f"提交成功，task_id: {task_id}，request_id: {rsp.get('request_id')}")

    started = time.time()
    while True:
        time.sleep(POLL_INTERVAL)
        info = request_json(f"{BASE_URL}/tasks/{task_id}")
        out = info.get("output") or {}
        status = out.get("task_status")
        print(f"[{int(time.time() - started):>4d}s] {status}")
        if status == "SUCCEEDED":
            video_url = out.get('video_url')
            print(f"视频地址: {video_url}")
            print(f"总耗时: {int(time.time() - started)}s")
            if len(sys.argv) > 3:
                save_path = Path(sys.argv[3])
                save_path.parent.mkdir(parents=True, exist_ok=True)
                urllib.request.urlretrieve(video_url, save_path)
                print(f"已保存: {save_path} ({save_path.stat().st_size / 1e6:.1f}MB)")
            return
        if status in ("FAILED", "CANCELED", "UNKNOWN"):
            print(f"任务失败: code={out.get('code')} message={out.get('message')}")
            return


if __name__ == "__main__":
    main()
