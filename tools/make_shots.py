"""manifest의 클립마다 숏 분할을 실행해 shots.json을 만든다.  .venv/bin/python tools/make_shots.py --data data/korean-eval"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fusion.timeline import shots_from_cuts  # noqa: E402


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--data", type=Path, default=Path("data/korean-eval"))
    a = p.parse_args()
    from shot_split.api import detect

    manifest = json.loads((a.data / "manifest.json").read_text(encoding="utf-8"))
    path = a.data / "shots.json"
    shots = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    for m in manifest:
        if m["clip_id"] in shots:
            continue
        cuts, duration = detect(a.data / m["file"])
        shots[m["clip_id"]] = shots_from_cuts(cuts, duration)  # CONTRACT: fusion.run과 같은 함수라 서버 숏과 같아야 한다.
        path.write_text(json.dumps(shots, ensure_ascii=False, indent=1), encoding="utf-8")
        print(m["clip_id"], len(shots[m["clip_id"]]), "숏", flush=True)


if __name__ == "__main__":
    main()
