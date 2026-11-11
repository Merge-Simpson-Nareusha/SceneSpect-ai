"""4개 클립 임시 테스트: 영상 → fusion.run → 한 파일 payload. 서버에서 실행하고 payload.json만 내려받는다.
python tools/run_probe.py --ckpt models/r2plus1d18/best_randomsplit.pt [--clips K010 K016 K055 K041] [--out outputs/probe]
이미 결과가 있는 클립은 다시 돌리지 않는다(재현 목적이 아님). 모델 없이 모으기만: --collect-only"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fusion.quadrant import build_payload  # noqa: E402

DEFAULT_CLIPS = ["K010", "K016", "K055", "K041"]  # 케이스 대표 후보: 격투(C1), 격투 스포츠(C2), 소리만 큰 비폭력(C3), 일상(C4)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--data", type=Path, default=Path("data/korean-eval"))
    p.add_argument("--ckpt", type=Path)
    p.add_argument("--clips", nargs="+", default=DEFAULT_CLIPS)
    p.add_argument("--out", type=Path, default=Path("outputs/probe"))
    p.add_argument("--collect-only", action="store_true", help="실행 없이 --out의 결과 JSON만 payload로 묶는다")
    a = p.parse_args()
    manifest = {m["clip_id"]: m for m in json.loads((a.data / "manifest.json").read_text(encoding="utf-8"))}
    a.out.mkdir(parents=True, exist_ok=True)
    paths = {}
    for cid in a.clips:
        dest = a.out / f"{cid}.json"
        if not dest.exists() and not a.collect_only:
            if a.ckpt is None:
                p.error("--ckpt가 필요하다")
            # WHY: --no-gate로 보류분까지 events에 남기고 --skip-speech로 YAMNet 경로만 본다. YAMNet은 켠 채로 둔다.
            subprocess.run([sys.executable, "-m", "fusion.run", str(a.data / manifest[cid]["file"]), "--ckpt", str(a.ckpt),
                            "--out", str(dest), "--work", str(a.out / "work" / cid), "--skip-speech", "--no-gate"], check=True)
        if dest.exists():
            paths[cid] = dest
    payload = build_payload(paths, {c: manifest[c]["category"] for c in paths})
    out = a.out / "payload.json"
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"payload {len(paths)}개 클립, 케이스 {payload['counts']} → {out}")


if __name__ == "__main__":
    main()
