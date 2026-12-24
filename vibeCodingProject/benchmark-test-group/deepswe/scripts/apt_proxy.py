#!/usr/bin/env python3
"""Small HTTP-only apt proxy that rewrites whitelisted upstreams to Aliyun mirrors."""
import os
from http import HTTPStatus
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

LISTEN_HOST = os.getenv("APT_PROXY_LISTEN", "172.17.0.1")
LISTEN_PORT = int(os.getenv("APT_PROXY_PORT", "18081"))
MIRROR_HOST = os.getenv("APT_MIRROR_HOST", "mirrors.cloud.aliyuncs.com")
ALLOWED = {
    "deb.debian.org": ("/debian/", "/debian-security/"),
    "security.debian.org": ("/debian-security/",),
    "archive.ubuntu.com": ("/ubuntu/",),
    "security.ubuntu.com": ("/ubuntu/",),
}
HOP_BY_HOP = {"connection", "proxy-connection", "keep-alive", "transfer-encoding", "upgrade"}


class AptProxy(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, format, *args):
        return

    def do_CONNECT(self):
        self.send_error(HTTPStatus.FORBIDDEN, "HTTPS tunneling is disabled")

    def do_GET(self):
        self.forward(send_body=True)

    def do_HEAD(self):
        self.forward(send_body=False)

    def forward(self, send_body):
        parsed = urlsplit(self.path)
        host = (parsed.hostname or self.headers.get("Host", "").split(":", 1)[0]).lower()
        path = parsed.path
        if not path.startswith("/"):
            path = "/" + path
        if parsed.query:
            path += "?" + parsed.query
        prefixes = ALLOWED.get(host, ())
        if not any(path.startswith(prefix) for prefix in prefixes):
            self.send_error(HTTPStatus.FORBIDDEN, "Apt upstream is not whitelisted")
            return
        headers = {
            key: value
            for key, value in self.headers.items()
            if key.lower() not in HOP_BY_HOP and key.lower() not in {"host", "proxy-authorization"}
        }
        headers["Host"] = MIRROR_HOST
        connection = HTTPConnection(MIRROR_HOST, 80, timeout=120)
        try:
            connection.request(self.command, path, headers=headers)
            response = connection.getresponse()
            body = response.read()
            self.send_response(response.status)
            for key, value in response.getheaders():
                if key.lower() not in HOP_BY_HOP and key.lower() != "content-length":
                    self.send_header(key, value)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Connection", "close")
            self.end_headers()
            if send_body:
                self.wfile.write(body)
        except Exception:
            self.send_error(HTTPStatus.BAD_GATEWAY, "Apt mirror request failed")
        finally:
            connection.close()
            self.close_connection = True


if __name__ == "__main__":
    server = ThreadingHTTPServer((LISTEN_HOST, LISTEN_PORT), AptProxy)
    server.serve_forever()
