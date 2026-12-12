#!/usr/bin/env python3
"""提交阶段（submit）网络矩阵压测 —— 在美国 ECS 上运行。

测量对象：客户端发出 POST 到收到响应状态行的全过程，拆成
TCP / TLS / body 上传 / 服务端等待（wait）四段，并记录上传曲线。

计时手法（已实测验证）：用「合法 Key + 合法端点 + 不存在的 model 名」触发
400/404 Model not exist。服务端必须收完整个 request body 才判定 model 非法，
因此可在**不创建任务、不计费**的前提下完整测量 body 上传耗时，支持 N 次重复采样。

环境变量（由 launch 脚本注入，不落盘、不回显）：
    HW_CN_KEY / HW_CN_HOST        北京 workspace 端点与 Key
    HW_CN_PUBLIC_HOST             北京公共域名
    HW_US_KEY / HW_US_HOST        美国 workspace 端点与 Key
    HW_US_PUBLIC_HOST             美国公共域名

用法：
    python3 bench_submit.py --out /root/hw/results/submit.jsonl
    python3 bench_submit.py --out x.jsonl --only cn-public --sizes 0,5000000 --n 5
"""
import argparse
import base64
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from http_timing import timed_request  # noqa: E402

SUBMIT_PATH = "/api/v1/services/aigc/video-generation/video-synthesis"
BAD_MODEL = "happywan-nonexistent-probe"

# (target 名, host 环境变量, key 环境变量)
TARGETS = [
    ("cn-ws", "HW_CN_HOST", "HW_CN_KEY"),
    ("cn-public", "HW_CN_PUBLIC_HOST", "HW_CN_KEY"),
    ("us-ws", "HW_US_HOST", "HW_US_KEY"),
    ("us-public", "HW_US_PUBLIC_HOST", "HW_US_KEY"),
    ("sg-ws", "HW_SG_HOST", "HW_SG_KEY"),
    ("sg-public", "HW_SG_PUBLIC_HOST", "HW_SG_KEY"),
]


def make_body(size_bytes):
    payload = {
        "model": BAD_MODEL,
        "input": {"prompt": "submit timing probe"},
        "parameters": {"reference_task_type": "auto", "resolution": "480P",
                       "duration": 2},
    }
    if size_bytes > 0:
        # os.urandom 比逐字节 random 快两个数量级；不可压缩内容更接近真实图片 base64
        raw = os.urandom(int(size_bytes * 3 / 4))
        b64 = base64.b64encode(raw).decode()
        payload["input"]["media"] = [{"type": "first_frame",
                                      "url": "data:image/jpeg;base64," + b64}]
    return json.dumps(payload, ensure_ascii=False).encode()


def curve_summary(timeline, points=10):
    """把分块上传曲线抽成等间隔样本，用于判断是否被入口限速（pacing）。"""
    if not timeline:
        return []
    step = max(1, len(timeline) // points)
    out = []
    prev_b, prev_t = 0, 0.0
    for b, t in timeline[::step]:
        dt = t - prev_t
        db = b - prev_b
        mbps = round(db * 8 / 1e6 / dt, 2) if dt > 0 else 0.0
        out.append({"at_mb": round(b / 1e6, 2), "t": round(t, 3), "mbps": mbps})
        prev_b, prev_t = b, t
    if timeline[-1][0] != out[-1]["at_mb"] * 1e6:
        b, t = timeline[-1]
        dt = t - prev_t
        db = b - prev_b
        out.append({"at_mb": round(b / 1e6, 2), "t": round(t, 3),
                    "mbps": round(db * 8 / 1e6 / dt, 2) if dt > 0 else 0.0})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--only", default="", help="逗号分隔的 target 名，只跑这些")
    ap.add_argument("--sizes", default="0,1000000,5000000,15000000,30000000")
    ap.add_argument("--n", default="", help="逗号分隔，与 sizes 一一对应；默认按大小递减")
    ap.add_argument("--gap", type=float, default=2.0, help="两次请求之间的间隔秒")
    ap.add_argument("--timeout", type=int, default=1200)
    ap.add_argument("--resolve-ip", default="",
                    help="把 host 固定解析到该 IP（GA / Anycast 对照；TLS SNI 与 Host 头仍用原域名）")
    args = ap.parse_args()
    resolve_ip = args.resolve_ip or os.environ.get("HW_RESOLVE_IP") or None

    sizes = [int(x) for x in args.sizes.split(",") if x.strip()]
    if args.n:
        ns = [int(x) for x in args.n.split(",")]
    else:
        ns = [20 if s == 0 else 10 if s <= 1e6 else 5 if s <= 5e6
              else 3 if s <= 15e6 else 2 for s in sizes]
    only = set(x for x in args.only.split(",") if x.strip())

    out_dir = os.path.dirname(os.path.abspath(args.out))
    if out_dir and not os.path.isdir(out_dir):
        os.makedirs(out_dir)

    total_runs = sum(ns) * len([t for t in TARGETS if not only or t[0] in only])
    print("计划请求数: %d" % total_runs, flush=True)

    done = 0
    with open(args.out, "a") as f:
        for tname, host_var, key_var in TARGETS:
            if only and tname not in only:
                continue
            host = os.environ.get(host_var)
            key = os.environ.get(key_var)
            if not host or not key:
                print("SKIP %s: 缺少 %s / %s" % (tname, host_var, key_var), flush=True)
                continue
            url = "https://%s%s" % (host, SUBMIT_PATH)
            headers = {"Authorization": "Bearer " + key,
                       "Content-Type": "application/json",
                       "X-DashScope-Async": "enable"}
            for size, n in zip(sizes, ns):
                body = make_body(size)
                for i in range(n):
                    t_wall = time.time()
                    try:
                        r = timed_request(url, "POST", headers, body,
                                          timeout=args.timeout,
                                          resolve_ip=resolve_ip)
                        rec = {
                            "target": tname, "host": host, "size": size,
                            "iter": i, "ts": round(t_wall, 3),
                            "status": r["status"],
                            "req_bytes": r["req_bytes"],
                            "t_tcp": r["t_tcp"], "t_tls": r["t_tls"],
                            "t_hdr_sent": r["t_hdr_sent"],
                            "t_body_sent": r["t_body_sent"],
                            "t_first_byte": r["t_first_byte"],
                            "t_end": r["t_end"],
                            "upload_sec": r["upload_sec"],
                            "upload_mbps": r["upload_mbps"],
                            "wait_sec": r["wait_sec"],
                            "curve": curve_summary(r["timeline"]),
                            "resp": r["body"][:120].decode("utf-8", "replace"),
                        }
                    except Exception as e:  # noqa: BLE001
                        rec = {"target": tname, "host": host, "size": size,
                               "iter": i, "ts": round(t_wall, 3),
                               "error": "%s: %s" % (type(e).__name__, str(e)[:200])}
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                    f.flush()
                    done += 1
                    print("[%d/%d] %s size=%d iter=%d -> %s" % (
                        done, total_runs, tname, size, i,
                        rec.get("error") or
                        "status=%s upload=%.2fs %.2fMbps wait=%.2fs total=%.2fs" % (
                            rec["status"], rec["upload_sec"], rec["upload_mbps"],
                            rec["wait_sec"], rec["t_end"])), flush=True)
                    time.sleep(args.gap)

    print("BENCH_DONE", flush=True)


if __name__ == "__main__":
    main()
