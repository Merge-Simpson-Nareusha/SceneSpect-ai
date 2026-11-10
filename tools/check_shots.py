"""기준 shots.json과 이 환경의 숏 분할 결과가 같은지 전체 클립에서 확인한다(GPU 서버 설치 확인용).
.venv-eval/bin/python tools/check_shots.py --data data/korean-eval [--clips K002 K004]"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]

from fusion.ablation import _same_shots  # noqa: E402
from fusion.timeline import shots_from_cuts  # noqa: E402
from make_shots import env_stamp  # noqa: E402


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--data", type=Path, default=Path("data/korean-eval"))
    p.add_argument("--clips", nargs="*", help="비워 두면 매니페스트의 전체 클립")
    a = p.parse_args()
    from shot_split.api import detect

    ref = json.loads((a.data / "shots.json").read_text(encoding="utf-8"))
    manifest = json.loads((a.data / "manifest.json").read_text(encoding="utf-8"))
    bad = []
    for m in manifest:
        cid = m["clip_id"]
        if a.clips and cid not in a.clips:
            continue
        cuts, duration = detect(a.data / m["file"])
        if not _same_shots(shots_from_cuts(cuts, duration), ref.get(cid), 100):
            bad.append(cid)
    print("환경:", json.dumps(env_stamp(), ensure_ascii=False))
    print("숏 일치:", not bad, f"(불일치 {len(bad)}개: {' '.join(bad)})" if bad else "")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
