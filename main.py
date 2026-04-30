#!/usr/bin/env python3
"""
Opera Mini Proxy Server - Railway Deploy
"""
import os
import ssl
import gzip
import re
import urllib.request
import urllib.error
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse

PORT = int(os.environ.get("PORT", 8080))
MAX_SIZE = 50 * 1024  # 50KB
TIMEOUT = 15
UA = "Opera/9.80 (MTK; Opera Mini/4.4; U; en) Presto/2.12.407 Version/12.50"


class ProxyHandler(BaseHTTPRequestHandler):

    def log_message(self, fmt, *args):
        print(f"[{self.address_string()}] {fmt % args}")

    def do_GET(self):  self._handle()
    def do_POST(self): self._handle()
    def do_HEAD(self): self._handle()

    def _handle(self):
        url = self.path
        if not url.startswith("http"):
            host = self.headers.get("Host", "")
            url = f"http://{host}{url}"

        print(f">> {url}")

        try:
            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE

            req = urllib.request.Request(
                url,
                headers={"User-Agent": UA, "Accept": "text/html,*/*", "Connection": "close"},
            )

            with urllib.request.urlopen(req, timeout=TIMEOUT, context=ctx) as resp:
                raw = resp.read(MAX_SIZE)
                ct  = resp.headers.get("Content-Type", "text/html")

                if resp.headers.get("Content-Encoding") == "gzip":
                    raw = gzip.decompress(raw)

                if "html" in ct.lower():
                    raw = self._simplify(raw, url)

                self._respond(raw, ct, resp.status)

        except Exception as e:
            err = f"<html><body><h2>Error</h2><p>{e}</p></body></html>"
            self._respond(err.encode(), "text/html", 502)

    def _simplify(self, raw, base_url):
        try:
            html = raw.decode("utf-8", errors="replace")
        except Exception:
            return raw

        html = re.sub(r'<script[^>]*>.*?</script>', '', html, flags=re.DOTALL | re.IGNORECASE)
        html = re.sub(r'<style[^>]*>.*?</style>',  '', html, flags=re.DOTALL | re.IGNORECASE)
        html = re.sub(r'<svg[^>]*>.*?</svg>',       '', html, flags=re.DOTALL | re.IGNORECASE)
        html = re.sub(r'<!--.*?-->',                 '', html, flags=re.DOTALL)

        parsed = urlparse(base_url)
        base   = f"{parsed.scheme}://{parsed.netloc}"

        def fix(m):
            h = m.group(1)
            if h.startswith("http"): return f'href="{h}"'
            if h.startswith("/"):    return f'href="{base}{h}"'
            return f'href="{base_url.rstrip("/")}/{h}"'

        html = re.sub(r'href="([^"]*)"', fix, html)

        css = ("<style>body{font-family:sans-serif;font-size:14px;"
               "margin:4px;background:#fff;color:#000}"
               "a{color:#00f}img{max-width:100%}</style>")
        html = html.replace("</head>", css + "</head>", 1)
        html = re.sub(r'\n\s*\n', '\n', html)

        return html.encode("utf-8")

    def _respond(self, content, ct, status=200):
        if isinstance(content, str):
            content = content.encode()
        self.send_response(status)
        self.send_header("Content-Type", ct)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(content)


if __name__ == "__main__":
    print(f"Starting Opera Mini Proxy on port {PORT}...")
    HTTPServer(("0.0.0.0", PORT), ProxyHandler).serve_forever()
