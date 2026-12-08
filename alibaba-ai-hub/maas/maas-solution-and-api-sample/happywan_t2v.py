"""HappyWan All-in-One 文生视频（无首帧）最小可用示例。

用法：
    python happywan_t2v.py                     # 用 DEFAULT_PROMPT（《静夜思》意境）
    python happywan_t2v.py "自定义提示词"        # 覆盖提示词
    DURATION=15 RATIO=16:9 python happywan_t2v.py

要点（2026-12-08 实测）：
1. 文生视频不带 input.media，只传 prompt 即可；happywan 默认走 reference_task_type=auto；
2. duration < 8 会命中平台「输出 2s」问题，本脚本把下限钉在 8；
3. 万相输出 24fps，720P 是像素预算档（实际约 92 万像素）而非固定 1280x720；
4. 任务查询接口不能带 X-DashScope-Async: enable，否则 403；
5. 生成地址是带签名的临时 URL，脚本落盘到 URL_OUT 供下载，终端只打印脱敏形式。
"""
import json
import os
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
RESOLUTION = os.getenv("RESOLUTION", "720P")
DURATION = max(8, int(os.getenv("DURATION", "10")))
RATIO = os.getenv("RATIO", "")  # 留空则不传，跟随平台默认比例
POLL_INTERVAL = 20
URL_OUT = Path(os.getenv("URL_OUT", "/tmp/happywan_last_url.txt"))

DEFAULT_PROMPT = (
    "古风写意画面：深夜的窗前，清冷的月光透过木格窗棂洒在青石地面上，"
    "地面泛起如霜的银白光泽。一位身着素白汉服的书生伫立窗边，"
    "缓缓抬起头望向窗外一轮皎洁明月，片刻后低下头，神情流露出思乡的惆怅。"
    "镜头从地上的霜光缓缓上摇，最后落在窗中的明月上。"
    "水墨淡彩风格，青蓝色调，月光如水，画面安静唯美。"
)


def mask(url: str) -> str:
    """脱敏：签名链接含 OSSAccessKeyId / Signature，终端与日志不回显明文。"""
    if not url:
        return "(空)"
    return url.split("?")[0] + "?<已脱敏>"


def call(url: str, payload: dict | None = None, async_task: bool = False) -> dict:
    headers = {"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"}
    if async_task:
        headers["X-DashScope-Async"] = "enable"
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, headers=headers, method="POST" if data else "GET")
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code}: {e.read().decode()[:400]}") from None


def main(prompt: str) -> None:
    params = {"resolution": RESOLUTION, "duration": DURATION, "prompt_extend": True, "watermark": False}
    if RATIO:
        params["ratio"] = RATIO

    print(f"提交文生视频：model={MODEL} resolution={RESOLUTION} duration={DURATION} ratio={RATIO or '默认'}")
    rsp = call(
        f"{BASE_URL}/services/aigc/video-generation/video-synthesis",
        {"model": MODEL, "input": {"prompt": prompt}, "parameters": params},
        async_task=True,
    )
    task_id = (rsp.get("output") or {}).get("task_id")
    if not task_id:
        raise SystemExit(f"提交失败: {json.dumps(rsp, ensure_ascii=False)}")
    print(f"task_id={task_id} request_id={rsp.get('request_id')}")

    started = time.time()
    while True:
        time.sleep(POLL_INTERVAL)
        out = call(f"{BASE_URL}/tasks/{task_id}").get("output") or {}
        status = out.get("task_status")
        print(f"[{int(time.time() - started):>4d}s] {status}", flush=True)
        if status == "SUCCEEDED":
            video_url = out.get("video_url") or ""
            URL_OUT.write_text(video_url)
            print(f"video_url={mask(video_url)}  (完整地址已写入 {URL_OUT})")
            print(f"耗时 {int(time.time() - started)}s")
            return
        if status in ("FAILED", "CANCELED", "UNKNOWN"):
            print(f"任务失败 code={out.get('code')} message={out.get('message')}")
            return


if __name__ == "__main__":
    import sys

    main(sys.argv[1] if len(sys.argv) > 1 else DEFAULT_PROMPT)
