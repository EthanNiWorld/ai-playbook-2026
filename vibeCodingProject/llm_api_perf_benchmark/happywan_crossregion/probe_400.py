#!/usr/bin/env python3
"""验证「零成本提交计时法」是否成立。

动机：每次真实提交都会创建任务并计费，无法做 N=20 的重复采样。
若服务端**必须收完整个 request body 才会返回业务错误**，就可以用
「合法 Key + 合法端点 + 故意写错的 model 名」触发 400，
在不产生任务、不计费的前提下，完整测量 TCP/TLS/body 上传/首字节各阶段耗时。

判定标准：
- 成立：t_body_sent 随 body 增大而线性增长，且 t_first_byte > t_body_sent
  （服务端收完 body 后才判定 model 非法）。
- 不成立：t_first_byte < t_body_sent（服务端提前返回，上传被中断），
  或大 body 直接被网关以 413/连接重置拒绝 —— 后者本身也是重要结论。

用法：
    ../.venv/bin/python probe_400.py cn --size 0
    ../.venv/bin/python probe_400.py us --size 40000000
"""
import argparse
import base64
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import endpoints  # noqa: E402
from http_timing import timed_request  # noqa: E402


def make_body(size_bytes: int, model: str) -> bytes:
    """构造一个含 base64 首帧的 body；size_bytes 为 base64 载荷目标大小。"""
    payload = {
        "model": model,
        "input": {"prompt": "计时探测"},
        "parameters": {"reference_task_type": "auto", "resolution": "480P",
                       "duration": 2},
    }
    if size_bytes > 0:
        # 用可复现的伪随机字节填充，模拟真实图片 base64 的不可压缩性
        raw = os.urandom(int(size_bytes * 3 / 4))
        b64 = base64.b64encode(raw).decode()
        payload["input"]["media"] = [{"type": "first_frame",
                                      "url": "data:image/jpeg;base64," + b64}]
    return json.dumps(payload, ensure_ascii=False).encode()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("region", choices=["cn", "us"])
    ap.add_argument("--size", type=int, default=0, help="base64 载荷字节数")
    ap.add_argument("--public", action="store_true", help="用公共域名而非 workspace 域名")
    ap.add_argument("--model", default=None, help="覆盖 model 名（默认用不存在的名字）")
    ap.add_argument("--timeout", type=int, default=900)
    args = ap.parse_args()

    ep = endpoints.build(args.region, use_public=args.public)
    model = args.model or ("happywan-nonexistent-%s" % args.region)
    body = make_body(args.size, model)

    r = timed_request(ep["submit_url"], "POST",
                      endpoints.auth_headers(ep["key"]), body,
                      timeout=args.timeout)

    out = {k: r[k] for k in ("status", "reason", "req_bytes", "t_tcp", "t_tls",
                             "t_hdr_sent", "t_body_sent", "t_first_byte", "t_end",
                             "upload_sec", "upload_mbps", "wait_sec")}
    out["host"] = ep["host_masked"]
    out["model_sent"] = model
    out["body_sent_before_response"] = r["t_body_sent"] <= r["t_first_byte"]
    out["resp"] = r["body"][:200].decode("utf-8", "replace")
    # 上传曲线抽样：看是否被入口限速（pacing）
    tl = r["timeline"]
    if tl:
        step = max(1, len(tl) // 8)
        out["upload_curve"] = [(round(b / 1e6, 2), round(t, 3)) for b, t in tl[::step]]
        out["upload_curve_last"] = (round(tl[-1][0] / 1e6, 2), round(tl[-1][1], 3))
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
