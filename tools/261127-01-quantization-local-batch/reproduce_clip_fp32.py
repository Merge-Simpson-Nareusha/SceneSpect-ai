#!/usr/bin/env python3
"""Repeat the local CLIP FP32 cut baseline on fight-30s; no quantized model is used."""
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"
for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
    os.environ[key] = "2"

import cv2
import torch
from transformers import CLIPModel, CLIPProcessor
from shot_split import detector as D
from shot_split.config import MODEL_NAME

VIDEO = ROOT / "docs/reports/261118-04-experiment-fight/fight.mp4"
REF = ROOT / "docs/reports/261118-04-experiment-fight/result.json"
OUT = ROOT / "docs/reports/261124-11-quantization-experiments/results"


def main(run):
    out = OUT / f"B2.0-fp32-repro-fight-30s-r{run:02d}.json"
    if out.exists():
        raise FileExistsError(out)
    if not VIDEO.exists():
        raise FileNotFoundError(VIDEO)
    t0 = time.perf_counter()
    processor = CLIPProcessor.from_pretrained(MODEL_NAME)
    model = CLIPModel.from_pretrained(MODEL_NAME).eval()
    load_s = time.perf_counter() - t0
    t1 = time.perf_counter()
    candidates, duration, fps = D.detect_video_changes(str(VIDEO), model, processor, "cpu")
    cuts = D.refine_candidates(D.merge_nearby_candidates(candidates), str(VIDEO), fps, duration)
    process_s = time.perf_counter() - t1
    cuts_s = [round(float(row["timestamp"]), 4) for row in cuts]
    ref = json.loads(REF.read_text(encoding="utf-8"))
    ref_cuts = [round(s["start_ms"] / 1000, 4) for s in ref["shots"][1:]]
    cap = cv2.VideoCapture(str(VIDEO))
    frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    video_fps = cap.get(cv2.CAP_PROP_FPS)
    cap.release()
    h = hashlib.sha256(VIDEO.read_bytes()).hexdigest()
    git = lambda *args: subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True).stdout.strip()
    doc = {
        "exp_id": "B2.0", "module": "scene_split", "variant": "fp32-repro", "run": run,
        "input": "fight-30s", "cpu_limit": 2, "env": "local-arm64",
        "env_fingerprint": {
            "git_head": git("rev-parse", "HEAD"), "branch": git("branch", "--show-current"),
            "lib_versions": {"torch": torch.__version__, "opencv": cv2.__version__, "transformers": __import__("transformers").__version__},
            "thread_env": {k: os.environ.get(k) for k in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS")},
            "host_load_1m": round(os.getloadavg()[0], 2), "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "measure_lock_held": True,
        },
        "metrics": {
            "elapsed_s": round(load_s + process_s, 4), "stage_s": {"scene_split": round(load_s + process_s, 4)},
            "rss_peak_mib": round(__import__("resource").getrusage(__import__("resource").RUSAGE_SELF).ru_maxrss / 2**20, 2),
            "stage_detail_s": {"model_load_s": round(load_s, 4), "process_s": round(process_s, 4),
                               "frame_count": frame_count, "video_fps": video_fps, "cuts": len(cuts_s),
                               "shots": len(cuts_s) + 1, "reference_cuts": len(ref_cuts),
                               "cut_count_delta_vs_reference": len(cuts_s) - len(ref_cuts),
                               "cut_times_s": cuts_s, "reference_cut_times_s": ref_cuts},
        },
        "notes": f"FP32 기준 재현 전용, run {run}; 양자화 비교·임계값 변경 없음. input_sha256={h}; model={MODEL_NAME}; local-arm64 결과로 기준 보고서(13숏)와 절대 비교하지 않고 반복 안정성 확인에 사용.",
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(doc["metrics"]["stage_detail_s"], ensure_ascii=False))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: reproduce_clip_fp32.py RUN")
    main(int(sys.argv[1]))
