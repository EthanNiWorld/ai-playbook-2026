#!/usr/bin/env python3
"""GA 链路诊断：对比「到 Anycast EIP」与「直连新加坡域名」的 TCP/TLS 握手耗时。

若 GA 生效，client→GA 美国接入点的 TCP 握手应在几毫秒级；直连新加坡约 200ms。
环境变量：HW_RESOLVE_IP（Anycast EIP）、HW_SG_HOST（新加坡 workspace 域名）
"""
import os
import socket
import ssl
import time


def probe(name, host, n=3):
    tcp_ms, tls_ms = [], []
    for _ in range(n):
        t0 = time.time()
        try:
            s = socket.create_connection((host, 443), timeout=10)
        except Exception as e:
            print("%-12s TCP FAIL %s" % (name, e))
            return
        t1 = time.time()
        try:
            ctx = ssl.create_default_context()
            s = ctx.wrap_socket(s, server_hostname=os.environ["HW_SG_HOST"])
        except Exception as e:
            print("%-12s TLS FAIL %s" % (name, e))
            s.close()
            return
        t2 = time.time()
        s.close()
        tcp_ms.append(round((t1 - t0) * 1000, 1))
        tls_ms.append(round((t2 - t1) * 1000, 1))
    print("%-12s tcp_ms=%s tls_ms=%s" % (name, tcp_ms, tls_ms))


def main():
    eip = os.environ.get("HW_RESOLVE_IP")
    host = os.environ.get("HW_SG_HOST")
    if not eip or not host:
        raise SystemExit("缺少 HW_RESOLVE_IP / HW_SG_HOST")
    parts = eip.split(".")
    print("EIP(masked): %s.%s.***.***" % (parts[0], parts[1]))
    probe("GA-EIP", eip)
    probe("direct-SG", host)


if __name__ == "__main__":
    main()
