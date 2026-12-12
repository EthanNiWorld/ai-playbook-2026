#!/usr/bin/env python3
"""OSS 素材链路计时（在 ECS 上运行）：下载跨洋素材 + 上传同地域素材 + 生成预签名 URL。

对应测试方案中的 T0 段（URL 方式特有）：
- T0-down：美国 ECS 从北京 OSS 拉素材（跨洋下行）
- T0-up  ：美国 ECS 把素材传到美国 OSS（同地域上行）

产物：
- /root/hw/results/oss.jsonl   逐次计时
- /root/hw/urls.json           预签名 URL（供 bench_task.py 使用；含签名，不回显）

环境变量：OSS_AK / OSS_SK（由 launch 注入，不落盘）
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ossx  # noqa: E402

# bucket 名属账号资源标识，不入库：由环境变量注入（HW_CN_BUCKET / HW_US_BUCKET），
# 缺省值为占位符，运行前须按实际 bucket 设置
CN_BUCKET = os.environ.get("HW_CN_BUCKET", "your-cn-bucket")
CN_ENDPOINT = "oss-cn-beijing.aliyuncs.com"
US_BUCKET = os.environ.get("HW_US_BUCKET", "your-us-bucket")
US_ENDPOINT = "oss-us-east-1.aliyuncs.com"
KEY_PREFIX = "hw-xregion/"
FILES = ["v8_720p.mp4", "v45_720p.mp4", "img_1080p.jpg"]


def download(bucket, key, endpoint, out_path, timeout=1800):
    """用预签名 URL 下载并计时（走 curl 的等价实现：纯标准库）。"""
    import http.client
    import ssl
    import urllib.parse
    url = ossx.presign_get(bucket, key, endpoint, 3600)
    u = urllib.parse.urlsplit(url)
    conn = http.client.HTTPSConnection(u.hostname, 443, timeout=timeout,
                                       context=ssl.create_default_context())
    t0 = time.time()
    conn.request("GET", u.path + "?" + u.query)
    resp = conn.getresponse()
    data = resp.read()
    t1 = time.time()
    conn.close()
    with open(out_path, "wb") as f:
        f.write(data)
    return {"op": "download", "bucket": bucket, "endpoint": endpoint, "key": key,
            "status": resp.status, "bytes": len(data),
            "sec": round(t1 - t0, 3),
            "mbps": round(len(data) * 8 / 1e6 / max(t1 - t0, 1e-6), 3)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="/root/hw/results/oss.jsonl")
    ap.add_argument("--urls", default="/root/hw/urls.json")
    ap.add_argument("--workdir", default="/root/hw/assets")
    ap.add_argument("--skip-download", action="store_true")
    args = ap.parse_args()

    if not os.path.isdir(args.workdir):
        os.makedirs(args.workdir)
    out_dir = os.path.dirname(os.path.abspath(args.out))
    if out_dir and not os.path.isdir(out_dir):
        os.makedirs(out_dir)

    urls = {}
    with open(args.out, "a") as f:
        for name in FILES:
            local = os.path.join(args.workdir, name)
            key = KEY_PREFIX + name

            if not args.skip_download or not os.path.exists(local):
                r = download(CN_BUCKET, key, CN_ENDPOINT, local)
                r["ts"] = round(time.time(), 3)
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
                f.flush()
                print("download %s: %s %.2fs %.2fMbps" % (
                    name, r["status"], r["sec"], r["mbps"]), flush=True)

            # 同地域上传到美国 bucket
            for attempt in range(2):
                r = ossx.put_object(US_BUCKET, key, local, US_ENDPOINT)
                r["op"] = "upload"
                r["ts"] = round(time.time(), 3)
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
                f.flush()
                print("upload %s: %s %.2fs %.2fMbps" % (
                    name, r["status"], r["sec"], r["mbps"]), flush=True)
                if r["status"] in (200, 201):
                    break
                time.sleep(3)

            urls[name] = {
                "cn": ossx.presign_get(CN_BUCKET, key, CN_ENDPOINT, 172800),
                "us": ossx.presign_get(US_BUCKET, key, US_ENDPOINT, 172800),
            }

    with open(args.urls, "w") as f:
        json.dump(urls, f)
    print("OSS_DONE", flush=True)


if __name__ == "__main__":
    main()
