#!/usr/bin/env python3
"""대시보드 로컬 서버: HTTP Range(영상 탐색) 지원, docs/와 data/261124-01-cpu-1gb/만 공개(.env 등 비공개).
사용: python3 tools/261124-02-serve-dashboard.py [포트]  →  /docs/reports/261124-04-cpu-1gb-dashboard.html"""
import os
import re
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ALLOW = ("/docs/", "/data/261124-01-cpu-1gb/")


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=str(ROOT), **k)

    def do_GET(self):
        path = self.path.split("?")[0]
        if not path.startswith(ALLOW) or ".." in path:
            return self.send_error(404)
        f = Path(self.translate_path(path))
        m = re.match(r"bytes=(\d*)-(\d*)", self.headers.get("Range", ""))
        if not (m and f.is_file()):
            return super().do_GET()
        size = f.stat().st_size
        a = int(m[1]) if m[1] else 0
        b = int(m[2]) if m[2] else size - 1
        b = min(b, size - 1)
        self.send_response(206)
        self.send_header("Content-Type", self.guess_type(str(f)))
        self.send_header("Content-Range", f"bytes {a}-{b}/{size}")
        self.send_header("Content-Length", str(b - a + 1))
        self.send_header("Accept-Ranges", "bytes")
        self.end_headers()
        with open(f, "rb") as fh:
            fh.seek(a)
            left = b - a + 1
            while left > 0:
                chunk = fh.read(min(1 << 20, left))
                if not chunk:
                    break
                try:
                    self.wfile.write(chunk)
                except (BrokenPipeError, ConnectionResetError):
                    break
                left -= len(chunk)


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    print(f"http://127.0.0.1:{port}/docs/reports/261124-04-cpu-1gb-dashboard.html")
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
