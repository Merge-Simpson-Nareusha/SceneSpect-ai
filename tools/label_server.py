"""평가셋 라벨 뷰어·편집 서버(표준 라이브러리만 사용).  python tools/label_server.py --data data/korean-eval --port 8765"""
import argparse
import json
import mimetypes
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

SITE = Path(__file__).with_name("label_site")


def apply_label(labels, shots, clip_id, shot_id, violent, kind, note):
    """라벨 하나를 사람 수정으로 반영한 새 dict를 반환한다. 모르는 클립·숏이나 bool이 아닌 값은 거부한다."""
    if clip_id not in shots or shot_id not in {s["shot_id"] for s in shots[clip_id]}:
        raise ValueError(f"알 수 없는 숏: {clip_id}/{shot_id}")
    if not isinstance(violent, bool):
        raise ValueError("violent는 true/false여야 한다")
    out = {**labels, clip_id: {**labels.get(clip_id, {})}}
    out[clip_id][shot_id] = {"violent": violent, "kind": kind, "source": "human", "note": note}
    return out


def export_ablation(labels, shots, clip_id):
    """fusion.ablation이 읽는 {shot_id: bool} 형식. 숏 하나라도 라벨이 없으면 거부한다."""
    row = labels.get(clip_id, {})
    missing = [s["shot_id"] for s in shots[clip_id] if s["shot_id"] not in row]
    if missing:
        raise ValueError(f"라벨 없는 숏: {missing}")
    return {s["shot_id"]: row[s["shot_id"]]["violent"] for s in shots[clip_id]}


def _write_json(path, data):
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)  # WHY: 저장 중 중단돼도 라벨 파일이 반쯤 쓰이지 않게 교체로 쓴다.


def save_label(data_dir, body):
    """요청 본문 하나를 labels.json과 클립별 ablation 파일에 저장하고 새 항목을 반환한다."""
    shots = json.loads((data_dir / "shots.json").read_text(encoding="utf-8"))
    labels = json.loads((data_dir / "labels.json").read_text(encoding="utf-8"))
    labels = apply_label(labels, shots, body["clip_id"], body["shot_id"], body["violent"],
                         body.get("kind", "none"), body.get("note", ""))
    _write_json(data_dir / "labels.json", labels)
    (data_dir / "labels").mkdir(exist_ok=True)
    try:
        _write_json(data_dir / "labels" / f"{body['clip_id']}.json", export_ablation(labels, shots, body["clip_id"]))
    except ValueError:
        pass  # 임시 라벨이 아직 덜 채워진 클립은 내보내지 않는다.
    return labels[body["clip_id"]][body["shot_id"]]


def export_all(data_dir):
    """labels.json 전체를 클립별 ablation 파일로 내보낸다. 내보낸 클립 id 목록을 반환한다."""
    shots = json.loads((data_dir / "shots.json").read_text(encoding="utf-8"))
    labels = json.loads((data_dir / "labels.json").read_text(encoding="utf-8"))
    (data_dir / "labels").mkdir(exist_ok=True)
    for cid in labels:
        _write_json(data_dir / "labels" / f"{cid}.json", export_ablation(labels, shots, cid))
    return list(labels)


def parse_range(header, size):
    """'bytes=a-b' → (시작, 끝) 포함 구간. 형식이 맞지 않거나 범위 밖이면 None(전체 응답)."""
    if not header or not header.startswith("bytes="):
        return None
    first, _, last = header[6:].partition("-")
    if first == "":
        start, end = max(0, size - int(last)), size - 1
    else:
        start, end = int(first), int(last) if last else size - 1
    end = min(end, size - 1)
    return (start, end) if start <= end and start < size else None


def make_handler(data_dir):
    class Handler(BaseHTTPRequestHandler):
        def _send(self, code, body, ctype="application/json; charset=utf-8", extra=None):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def _file(self, path):
            if not path.is_file():
                return self._send(404, b"not found", "text/plain")
            size = path.stat().st_size
            ctype = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
            rng = parse_range(self.headers.get("Range"), size)
            with open(path, "rb") as f:
                if rng:
                    f.seek(rng[0])
                    body = f.read(rng[1] - rng[0] + 1)
                    return self._send(206, body, ctype, {"Content-Range": f"bytes {rng[0]}-{rng[1]}/{size}", "Accept-Ranges": "bytes"})
                return self._send(200, f.read(), ctype, {"Accept-Ranges": "bytes"})

        def do_GET(self):
            path = unquote(urlparse(self.path).path)
            if path == "/api/data":
                load = lambda n: json.loads((data_dir / n).read_text(encoding="utf-8"))
                return self._send(200, json.dumps({"manifest": load("manifest.json"), "shots": load("shots.json"),
                                                   "labels": load("labels.json")}, ensure_ascii=False).encode())
            if path.startswith("/data/"):
                target = (data_dir / path[6:]).resolve()
                # CONSTRAINT: 데이터 폴더 밖 파일은 읽지 못한다.
                if data_dir.resolve() not in target.parents:
                    return self._send(403, b"forbidden", "text/plain")
                return self._file(target)
            return self._file(SITE / ("index.html" if path == "/" else path.lstrip("/")))

        def do_POST(self):
            if urlparse(self.path).path != "/api/label":
                return self._send(404, b"not found", "text/plain")
            try:
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
                entry = save_label(data_dir, body)
            except (ValueError, KeyError) as e:
                return self._send(400, json.dumps({"error": str(e)}, ensure_ascii=False).encode())
            return self._send(200, json.dumps(entry, ensure_ascii=False).encode())

        def log_message(self, *args):
            pass

    return Handler


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--data", type=Path, default=Path("data/korean-eval"))
    p.add_argument("--port", type=int, default=8765)
    a = p.parse_args()
    # CONSTRAINT: 로컬 전용. 라벨 수정 API에 인증이 없으므로 127.0.0.1에만 바인딩한다.
    server = ThreadingHTTPServer(("127.0.0.1", a.port), make_handler(a.data))
    print(f"http://127.0.0.1:{a.port}/  (뷰어)   http://127.0.0.1:{a.port}/edit.html  (라벨 수정)")
    server.serve_forever()


if __name__ == "__main__":
    main()
