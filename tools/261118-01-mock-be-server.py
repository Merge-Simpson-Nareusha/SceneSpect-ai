"""로컬 모의 BE: Fusion 진행·결과 PUT을 받아 runs/mock-be/에 저장한다.  python tools/261118-01-mock-be-server.py [포트]"""
import json
import re
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

OUT = Path("runs/mock-be")
# CONTRACT: 경로는 docs/plans/261111-02-fusion-result-storage-api.yaml과 같다.
ROUTE = re.compile(r"^/api/v1/analyses/([A-Za-z0-9_-]+)/(fusion-result|fusion-progress)$")


class Handler(BaseHTTPRequestHandler):
    def do_PUT(self):
        match = ROUTE.match(self.path)
        if not match:
            return self._reply(404)
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
        except ValueError:
            return self._reply(400)
        analysis_id, kind = match.groups()
        OUT.mkdir(parents=True, exist_ok=True)
        # WHY: result는 최신본 하나로 교체하고 progress는 순서대로 쌓아 단계 변화를 확인한다.
        if kind == "fusion-result":
            (OUT / f"{analysis_id}.result.json").write_text(json.dumps(body, ensure_ascii=False, indent=2), encoding="utf-8")
        else:
            with (OUT / f"{analysis_id}.progress.jsonl").open("a", encoding="utf-8") as f:
                f.write(json.dumps(body, ensure_ascii=False) + "\n")
        print(f"PUT {self.path} status={body.get('status', 'stored')}", flush=True)
        self._reply(201 if kind == "fusion-result" else 204)

    def _reply(self, code):
        self.send_response(code)
        self.send_header("Content-Length", "0")
        self.end_headers()


if __name__ == "__main__":
    # CONSTRAINT: 인증이 없으므로 외부에 열리지 않게 로컬 루프백에만 바인딩한다.
    HTTPServer(("127.0.0.1", int(sys.argv[1]) if len(sys.argv) > 1 else 9000), Handler).serve_forever()
