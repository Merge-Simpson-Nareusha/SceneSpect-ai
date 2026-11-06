"""서버에서 평가셋 전체를 YAMNet 있는 버전·없는 버전으로 실행한다.
python tools/run_eval_batch.py --data data/korean-eval --ckpt models/r2plus1d18/best_randomsplit.pt --out outputs/eval"""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

VERSIONS = {"yamnet": [], "no-yamnet": ["--skip-audio"]}  # WHY: 같은 코드·체크포인트에서 --skip-audio만 다르게 한다.


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--data", type=Path, default=Path("data/korean-eval"))
    p.add_argument("--ckpt", type=Path, required=True)
    p.add_argument("--out", type=Path, default=Path("outputs/eval"))
    p.add_argument("--with-speech", action="store_true", help="기본은 Whisper를 끈다(YAMNet 비교와 무관)")
    a = p.parse_args()
    manifest = json.loads((a.data / "manifest.json").read_text(encoding="utf-8"))
    timing = {}
    for version, extra in VERSIONS.items():
        (a.out / version).mkdir(parents=True, exist_ok=True)
        for m in manifest:
            dest = a.out / version / f"{m['clip_id']}.json"
            if dest.exists():
                continue
            cmd = [sys.executable, "-m", "fusion.run", str(a.data / m["file"]), "--ckpt", str(a.ckpt),
                   "--out", str(dest), "--work", str(a.out / "work" / m["clip_id"]), *extra]
            if not a.with_speech:
                cmd.append("--skip-speech")
            t0 = time.time()
            ok = subprocess.run(cmd).returncode == 0
            timing[f"{version}/{m['clip_id']}"] = {"seconds": round(time.time() - t0, 1), "ok": ok}
            (a.out / "timing.json").write_text(json.dumps(timing, indent=1), encoding="utf-8")
    print("끝. 다음: python -m fusion.ablation", a.out / "yamnet", a.data / "labels")


if __name__ == "__main__":
    main()
