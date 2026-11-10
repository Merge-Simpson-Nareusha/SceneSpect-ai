"""manifest의 클립마다 숏 분할을 실행해 shots.json을 만든다.  .venv/bin/python tools/make_shots.py --data data/korean-eval"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fusion.timeline import shots_from_cuts  # noqa: E402


def env_stamp():
    """숏을 만든 환경. 나중에 기준과 어긋나면 이 값부터 비교한다(숏 분할은 패키지 버전에 따라 컷이 달라졌다)."""
    import cv2
    import torch
    import transformers

    from shot_split.utils import get_device

    return {"device": str(get_device()), "torch": torch.__version__, "transformers": transformers.__version__,
            "opencv": cv2.__version__, "python": sys.version.split()[0]}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--data", type=Path, default=Path("data/korean-eval"))
    p.add_argument("--out", type=Path, help="기본은 <data>/shots.json. 환경 기록은 같은 이름의 .meta.json")
    p.add_argument("--force", action="store_true", help="이미 있는 클립도 다시 만든다(기준 환경을 바꿀 때)")
    a = p.parse_args()
    from shot_split.api import detect

    manifest = json.loads((a.data / "manifest.json").read_text(encoding="utf-8"))
    path = a.out or a.data / "shots.json"
    shots = {} if a.force else json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    path.with_suffix(".meta.json").write_text(json.dumps(env_stamp(), ensure_ascii=False, indent=1), encoding="utf-8")
    for m in manifest:
        if m["clip_id"] in shots:
            continue
        cuts, duration = detect(a.data / m["file"])
        shots[m["clip_id"]] = shots_from_cuts(cuts, duration)  # CONTRACT: fusion.run과 같은 함수라 서버 숏과 같아야 한다.
        path.write_text(json.dumps(shots, ensure_ascii=False, indent=1), encoding="utf-8")
        print(m["clip_id"], len(shots[m["clip_id"]]), "숏", flush=True)


if __name__ == "__main__":
    main()
