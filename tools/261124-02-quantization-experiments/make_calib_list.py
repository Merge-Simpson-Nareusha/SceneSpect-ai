#!/usr/bin/env python3
"""PTQ 보정용 클립 목록 생성. grouped manifest의 train 행에서만, 클래스별 N개를 시드 고정으로 뽑는다.
validation/test와 겹치지 않고, 평가 입력(pilot-5min, fight.mp4)과도 무관하다. 영상은 읽지 않는다.
Usage: python3 make_calib_list.py [--n 100] [--seed 42]
"""
import argparse, json, random
from pathlib import Path

HERE = Path(__file__).resolve().parent
MANIFEST = HERE.parents[1] / "docs/reports/261027-01-rwf2000-review/grouped-train-validation-manifest.jsonl"
RWF = "data/rwf2000/extracted/RWF-2000"

ap = argparse.ArgumentParser()
ap.add_argument("--n", type=int, default=100, help="클래스별 개수")
ap.add_argument("--seed", type=int, default=42)
a = ap.parse_args()

rows = [json.loads(l) for l in open(MANIFEST) if l.strip()]
out = []
for label in ("violent", "non_violent"):
    pool = sorted(r["path"] for r in rows if r["split"] == "train" and r["label"] == label)
    # ponytail: 그룹(원본 영상) 균등 추출 아님 — 보정용이라 단순 무작위, 편향이 보이면 그룹별 1개로 바꾼다
    out += random.Random(a.seed).sample(pool, min(a.n, len(pool)))
missing = [p for p in out if not (HERE.parents[1] / RWF / p).exists()]
assert not missing, f"파일 없음 {len(missing)}개: {missing[:3]}"
(HERE / "calib-list.txt").write_text("\n".join(f"{RWF}/{p}" for p in out) + "\n")
print(f"{len(out)} clips -> calib-list.txt (seed {a.seed})")
