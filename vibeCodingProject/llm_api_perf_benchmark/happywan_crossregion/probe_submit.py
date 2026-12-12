#!/usr/bin/env python3
"""可用性验证：两把测试 Key + 各自地域公共域名，能否创建 HappyWan 任务。

目的（零假设验证，不做性能结论——性能必须在 us-east-1 ECS 上测）：
1. 官方文档称 HappyWan「仅支持业务空间专属域名」，但 .env 中的 US 测试 Key
   只在公共域名 dashscope-us.aliyuncs.com 鉴权通过，US workspace ID 未知。
   本脚本实测公共域名能否真正创建任务，以判断是否必须向用户索取 US workspace ID。
2. 校验 model code：happywan-prime（北京）/ happywan-prime-us（美国弗吉尼亚）。
3. 顺带记录服务端 submit_time / scheduled_time / end_time，验证时间字段语义。

成本：480P × 2s 文生视频，每地域 1 次。

用法：
    ../.venv/bin/python probe_submit.py cn
    ../.venv/bin/python probe_submit.py us
"""
import json
import re
import sys
import time
from pathlib import Path

from dotenv import dotenv_values

sys.path.insert(0, str(Path(__file__).resolve().parent))
from http_timing import timed_request  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[3]
ENV_PATH = REPO_ROOT / ".env"

TARGETS = {
    "cn": {
        "host": "dashscope.aliyuncs.com",
        "key_var": "DASHSCOPE_API_KEY_CN_TEST",
        "model": "happywan-prime",
    },
    "us": {
        "host": "dashscope-us.aliyuncs.com",
        "key_var": "DASHSCOPE_API_KEY_US_ONLY_TEST",
        "model": "happywan-prime-us",
    },
}

SUBMIT_PATH = "/api/v1/services/aigc/video-generation/video-synthesis"
PROMPT = "一只橘猫在洒满阳光的木地板上伸懒腰，镜头缓慢推近，写实风格。"


def load_key(var):
    vals = {k: v for k, v in dotenv_values(ENV_PATH).items() if v}
    if var not in vals:
        raise SystemExit("缺少环境变量 %s" % var)
    return vals[var]


def main():
    which = sys.argv[1] if len(sys.argv) > 1 else "cn"
    tgt = TARGETS[which]
    key = load_key(tgt["key_var"])

    body = json.dumps({
        "model": tgt["model"],
        "input": {"prompt": PROMPT},
        "parameters": {"reference_task_type": "auto", "resolution": "480P",
                       "ratio": "adaptive", "duration": 2, "audio": True},
    }, ensure_ascii=False).encode()

    headers = {"Authorization": "Bearer " + key,
               "Content-Type": "application/json",
               "X-DashScope-Async": "enable"}

    print("=== 提交 %s (%s @ %s) ===" % (which, tgt["model"], tgt["host"]))
    r = timed_request("https://%s%s" % (tgt["host"], SUBMIT_PATH),
                      "POST", headers, body, timeout=300)
    print(json.dumps({k: r[k] for k in ("status", "req_bytes", "t_tcp", "t_tls",
                                        "t_body_sent", "t_first_byte", "t_end",
                                        "upload_mbps", "wait_sec")},
                     ensure_ascii=False))
    print("resp:", r["body"][:400].decode("utf-8", "replace"))

    try:
        resp = json.loads(r["body"].decode())
    except Exception:
        raise SystemExit("响应非 JSON，终止")

    task_id = (resp.get("output") or {}).get("task_id")
    if not task_id:
        raise SystemExit("未拿到 task_id，终止")

    print("\n=== 轮询 ===")
    q_headers = {"Authorization": "Bearer " + key}
    t0 = time.time()
    while time.time() - t0 < 900:
        time.sleep(15)
        q = timed_request("https://%s/api/v1/tasks/%s" % (tgt["host"], task_id),
                          "GET", q_headers, None, timeout=60)
        info = json.loads(q["body"].decode())
        out = info.get("output") or {}
        print("[%3ds] %s" % (int(time.time() - t0), out.get("task_status")))
        if out.get("task_status") == "SUCCEEDED":
            url = out.get("video_url", "")
            print(json.dumps({
                "submit_time": out.get("submit_time"),
                "scheduled_time": out.get("scheduled_time"),
                "end_time": out.get("end_time"),
                "usage": info.get("usage"),
                "video_url_host": re.sub(r"^(https?://[^/]+).*", r"\1", url),
            }, ensure_ascii=False, indent=2))
            return
        if out.get("task_status") in ("FAILED", "CANCELED", "UNKNOWN"):
            print("失败:", json.dumps(out, ensure_ascii=False)[:400])
            return
    print("轮询超时")


if __name__ == "__main__":
    main()
