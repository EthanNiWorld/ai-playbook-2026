#!/usr/bin/env python3
"""分阶段 HTTP 计时工具（纯标准库，兼容 Python 3.6+，本地与 ECS 共用）。

相比 curl -w 的价值：可按分块发送 body，逐块记录时间戳，从而还原
「上传吞吐是否被入口限速（pacing）」这一跨洋关键现象，而不只是总耗时。

用法（模块）：
    from http_timing import timed_request
    r = timed_request("dashscope-us.aliyuncs.com", "POST", path, headers, body)
    # r["t_dns"], r["t_tcp"], r["t_tls"], r["t_hdr_sent"], r["t_body_sent"],
    # r["t_first_byte"], r["t_end"], r["upload_timeline"], r["status"], r["body"]

命令行自检：
    python3 http_timing.py https://example.com
"""
import base64
import json
import socket
import ssl
import sys
import time
import urllib.parse

CHUNK = 64 * 1024  # 64KB 分块，兼顾时间分辨率与系统调用开销


def _split_url(url):
    u = urllib.parse.urlsplit(url)
    host = u.hostname
    port = u.port or (443 if u.scheme == "https" else 80)
    path = u.path or "/"
    if u.query:
        path += "?" + u.query
    return u.scheme, host, port, path


def timed_request(url, method="GET", headers=None, body=None, timeout=600,
                  chunk=CHUNK, resolve_ip=None, keep_sock=False):
    """发起一次 HTTPS 请求并返回分阶段计时。

    resolve_ip: 若给定，则把 host 解析固定到该 IP（用于 GA / Anycast 对照）。
    """
    scheme, host, port, path = _split_url(url)
    headers = dict(headers or {})
    if not any(k.lower() == "host" for k in headers):
        headers["Host"] = host if port == 443 else "%s:%d" % (host, port)
    body = body if body is not None else b""
    timeline = []

    t0 = time.time()
    if resolve_ip:
        sock = socket.create_connection((resolve_ip, port), timeout=timeout)
    else:
        sock = socket.create_connection((host, port), timeout=timeout)
    t_tcp = time.time()

    if scheme == "https":
        ctx = ssl.create_default_context()
        sock = ctx.wrap_socket(sock, server_hostname=host)
        t_tls = time.time()
    else:
        t_tls = t_tcp

    conn = _RawConn(sock)
    conn.putrequest(method, path)
    for k, v in headers.items():
        conn.putheader(k, v)
    conn.putheader("Content-Length", str(len(body)))
    conn.endheaders()
    t_hdr = time.time()

    sent = 0
    if body:
        for i in range(0, len(body), chunk):
            blk = body[i:i + chunk]
            conn.send(blk)
            sent += len(blk)
            timeline.append((sent, time.time() - t0))
    t_body = time.time()

    status, reason, resp_headers, resp_body = conn.read_response()
    t_first = conn.t_status_line  # 收到响应状态行 = 首字节
    t_end = time.time()

    sock.close()

    def rel(t):
        return round(t - t0, 4)

    return {
        "url": url,
        "host": host,
        "method": method,
        "status": status,
        "reason": reason,
        "req_bytes": len(body),
        "resp_bytes": len(resp_body),
        "t_dns": 0.0,  # create_connection 内部含 DNS，未单独拆分
        "t_tcp": rel(t_tcp),
        "t_tls": rel(t_tls),
        "t_hdr_sent": rel(t_hdr),
        "t_body_sent": rel(t_body),
        "t_first_byte": rel(t_first),
        "t_end": rel(t_end),
        "upload_sec": round(t_body - t_hdr, 4),
        "upload_mbps": round(len(body) * 8 / 1e6 / max(t_body - t_hdr, 1e-6), 3)
        if body else 0.0,
        "wait_sec": round(t_first - t_body, 4),  # 服务端处理 + 首字节等待
        "timeline": timeline,
        "resp_headers": resp_headers,
        "body": resp_body,
    }


class _RawConn:
    """极简 HTTP/1.1 客户端：只为拿到精确时间点，不做重定向/压缩等处理。"""

    def __init__(self, sock):
        self.sock = sock
        self._buf = b""
        self.t_status_line = None

    def putrequest(self, method, path):
        self._req = "%s %s HTTP/1.1\r\n" % (method, path)
        self._hdr = []

    def putheader(self, k, v):
        self._hdr.append("%s: %s\r\n" % (k, v))

    def endheaders(self):
        head = self._req + "".join(self._hdr) + "\r\n"
        self.sock.sendall(head.encode())

    def send(self, data):
        self.sock.sendall(data)

    def _read_line(self):
        while b"\r\n" not in self._buf:
            d = self.sock.recv(65536)
            if not d:
                raise ConnectionError("连接被对端关闭（读状态行）")
            self._buf += d
        line, _, self._buf = self._buf.partition(b"\r\n")
        return line.decode("latin-1")

    def _read_exact(self, n):
        while len(self._buf) < n:
            d = self.sock.recv(65536)
            if not d:
                raise ConnectionError("连接被对端关闭（读 body）")
            self._buf += d
        out, self._buf = self._buf[:n], self._buf[n:]
        return out

    def read_response(self):
        status_line = self._read_line()
        self.t_status_line = time.time()
        parts = status_line.split(" ", 2)
        status = int(parts[1])
        reason = parts[2] if len(parts) > 2 else ""
        headers = {}
        while True:
            line = self._read_line()
            if not line:
                break
            k, _, v = line.partition(":")
            headers[k.strip().lower()] = v.strip()

        if headers.get("transfer-encoding", "").lower() == "chunked":
            chunks = []
            while True:
                size_line = self._read_line()
                size = int(size_line.split(";")[0].strip() or "0", 16)
                if size == 0:
                    self._read_line()
                    break
                chunks.append(self._read_exact(size))
                self._read_line()
            body = b"".join(chunks)
        elif "content-length" in headers:
            body = self._read_exact(int(headers["content-length"]))
        else:
            body = b""
            while True:
                d = self.sock.recv(65536)
                if not d:
                    break
                body += d
        return status, reason, headers, body


def summarize(r, max_body=300):
    """打印用摘要（不含敏感头）。"""
    out = {k: r[k] for k in ("host", "method", "status", "req_bytes", "resp_bytes",
                             "t_tcp", "t_tls", "t_body_sent", "t_first_byte",
                             "t_end", "upload_sec", "upload_mbps", "wait_sec")}
    out["body"] = r["body"][:max_body].decode("utf-8", "replace")
    return out


if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else "https://example.com"
    res = timed_request(target, "GET")
    print(json.dumps(summarize(res), ensure_ascii=False, indent=2))
