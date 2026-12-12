#!/usr/bin/env python3
"""极简 OSS V1 签名客户端（纯标准库，兼容 Python 3.6+，本地与 ECS 共用）。

用途：
1. 在 ECS 上用 PUT 直接上传素材并计时（测「客户端上传素材到 OSS」这一段）；
2. 生成预签名 GET URL 供 DashScope 回源拉取；
3. 创建测试用 bucket。

不依赖 ossutil / SDK，凭证只从环境变量或 .env 读取，全程不回显。

环境变量：
    OSS_AK / OSS_SK        凭证（缺省回落到仓库 .env 的 Test-Aliyun-*）
    OSS_ENDPOINT           形如 oss-cn-beijing.aliyuncs.com

用法：
    python3 ossx.py put --bucket B --key k --file f [--endpoint E] [--timing out.json]
    python3 ossx.py sign --bucket B --key k [--expires 86400]
    python3 ossx.py mkbucket --bucket B --endpoint oss-us-east-1.aliyuncs.com
"""
import argparse
import base64
import hashlib
import hmac
import json
import os
import sys
import time
import urllib.parse
from email.utils import formatdate

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def read_env():
    here = os.path.dirname(os.path.abspath(__file__))
    env_path = os.path.normpath(os.path.join(here, "..", "..", "..", ".env"))
    vals = {}
    if os.path.exists(env_path):
        for line in open(env_path):
            s = line.strip()
            if not s or s.startswith("#") or "=" not in s:
                continue
            k, _, v = s.partition("=")
            vals[k.strip()] = v.strip().strip('"').strip("'")
    return vals


def creds():
    env = read_env()
    ak = os.environ.get("OSS_AK") or env.get("Test-Aliyun-AccessKey-ID")
    sk = os.environ.get("OSS_SK") or env.get("Test-Aliyun-AccessKey-Secret")
    if not ak or not sk:
        raise SystemExit("缺少 OSS 凭证（OSS_AK/OSS_SK 或 .env 的 Test-Aliyun-*）")
    return ak, sk


def _sign(sk, string_to_sign):
    return base64.b64encode(hmac.new(sk.encode(), string_to_sign.encode(),
                                     hashlib.sha1).digest()).decode()


def _request(method, host, path, headers, body=None, timeout=600):
    import http.client
    import ssl
    conn = http.client.HTTPSConnection(host, 443, timeout=timeout,
                                       context=ssl.create_default_context())
    t0 = time.time()
    conn.request(method, path, body=body, headers=headers)
    resp = conn.getresponse()
    data = resp.read()
    t1 = time.time()
    conn.close()
    return resp.status, dict(resp.getheaders()), data, t0, t1


def put_object(bucket, key, filepath, endpoint, timeout=1800):
    """PUT 上传并返回分阶段计时（连接+上传+响应）。"""
    ak, sk = creds()
    host = "%s.%s" % (bucket, endpoint)
    with open(filepath, "rb") as f:
        data = f.read()
    md5 = base64.b64encode(hashlib.md5(data).digest()).decode()
    ctype = "application/octet-stream"
    date = formatdate(usegmt=True)
    resource = "/%s/%s" % (bucket, key)
    sts = "PUT\n%s\n%s\n%s\n%s" % (md5, ctype, date, resource)
    headers = {
        "Host": host,
        "Date": date,
        "Content-Type": ctype,
        "Content-MD5": md5,
        "Content-Length": str(len(data)),
        "Authorization": "OSS %s:%s" % (ak, _sign(sk, sts)),
    }
    status, rh, body, t0, t1 = _request("PUT", host, "/" + key, headers, data, timeout)
    return {
        "status": status,
        "bucket": bucket,
        "key": key,
        "endpoint": endpoint,
        "bytes": len(data),
        "sec": round(t1 - t0, 3),
        "mbps": round(len(data) * 8 / 1e6 / max(t1 - t0, 1e-6), 3),
        "resp": body[:200].decode("utf-8", "replace"),
    }


def presign_get(bucket, key, endpoint, expires_in=86400):
    ak, sk = creds()
    expires = int(time.time()) + expires_in
    resource = "/%s/%s" % (bucket, key)
    sts = "GET\n\n\n%d\n%s" % (expires, resource)
    sig = _sign(sk, sts)
    return "https://%s.%s/%s?OSSAccessKeyId=%s&Expires=%d&Signature=%s" % (
        bucket, endpoint, urllib.parse.quote(key), ak, expires,
        urllib.parse.quote(sig))


def make_bucket(bucket, endpoint, acl="private"):
    ak, sk = creds()
    host = "%s.%s" % (bucket, endpoint)
    date = formatdate(usegmt=True)
    sts = "PUT\n\n\n%s\nx-oss-acl:%s\n/%s/" % (date, acl, bucket)
    headers = {"Host": host, "Date": date, "x-oss-acl": acl,
               "Authorization": "OSS %s:%s" % (ak, _sign(sk, sts))}
    status, rh, body, t0, t1 = _request("PUT", host, "/", headers, b"", 120)
    return {"status": status, "bucket": bucket, "endpoint": endpoint,
            "resp": body[:300].decode("utf-8", "replace")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["put", "sign", "mkbucket"])
    ap.add_argument("--bucket", required=True)
    ap.add_argument("--key", default="")
    ap.add_argument("--file", default="")
    ap.add_argument("--endpoint", default=os.environ.get(
        "OSS_ENDPOINT", "oss-cn-beijing.aliyuncs.com"))
    ap.add_argument("--expires", type=int, default=86400)
    ap.add_argument("--timing", default="", help="把计时结果追加写入该 jsonl")
    args = ap.parse_args()

    if args.action == "put":
        r = put_object(args.bucket, args.key, args.file, args.endpoint)
        if args.timing:
            with open(args.timing, "a") as f:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        # 回显时抹掉签名相关字段，只留结论
        print(json.dumps({k: r[k] for k in ("status", "bucket", "key", "endpoint",
                                           "bytes", "sec", "mbps", "resp")},
                         ensure_ascii=False))
    elif args.action == "sign":
        print(presign_get(args.bucket, args.key, args.endpoint, args.expires))
    else:
        print(json.dumps(make_bucket(args.bucket, args.endpoint), ensure_ascii=False))


if __name__ == "__main__":
    main()
