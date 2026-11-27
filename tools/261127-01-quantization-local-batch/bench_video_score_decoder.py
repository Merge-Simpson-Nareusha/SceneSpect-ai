#!/usr/bin/env python3
"""One paired local ARM64 benchmark: current per-frame seeks vs one sequential decode pass."""
import hashlib
import json
import os
import resource
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import cv2
import numpy as np
import torch
from fusion import visual
from fusion.timeline import shot_windows, shots_from_cuts
from r2plus1d_training.video import preprocess_video

VIDEO = ROOT / "data/261124-01-cpu-1gb/pilot-5min.mp4"
CKPT = ROOT / "gpu-bundle/multimodal-fusion/models/r2plus1d18/best_randomsplit.pt"
OUT = ROOT / "docs/reports/261124-11-quantization-experiments/results"
torch.set_num_threads(4)


def indices_for(video):
    cap = cv2.VideoCapture(str(video))
    try:
        fps = cap.get(cv2.CAP_PROP_FPS)
        count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    finally:
        cap.release()
    if fps <= 0 or count <= 0:
        raise ValueError(f"invalid video metadata fps={fps}, frames={count}")
    windows = shot_windows(shots_from_cuts([], count / fps))
    stride = visual.stride_for(fps)
    frame_windows = []
    for w in windows:
        first, last = visual.shot_frame_range(w["start_ms"], w["end_ms"], fps, count)
        frame_windows.extend(visual.sample_windows(first, last, stride))
    return windows, frame_windows, fps, count


def prep_rgb(rgb):
    return preprocess_video(torch.from_numpy(rgb[None, ...]))[:, 0].clone()


def score_clips(model, clips, prep_s):
    values = []
    prep_total = 0.0
    infer_total = 0.0
    for frames in clips:
        t = time.perf_counter()
        clip = prep_s(frames)
        prep_total += time.perf_counter() - t
        t = time.perf_counter()
        with torch.inference_mode():
            values.append(round(torch.softmax(model(clip.unsqueeze(0)), dim=1)[0, 1].item(), 4))
        infer_total += time.perf_counter() - t
    return values, prep_total, infer_total


def seek_strategy(model, frame_windows):
    decode_s = 0.0
    clips = []
    t0 = time.perf_counter()
    cap = cv2.VideoCapture(str(VIDEO))
    try:
        for indices in frame_windows:
            rgb_frames = []
            for idx in indices:
                t = time.perf_counter()
                cap.set(cv2.CAP_PROP_POS_FRAMES, int(idx))
                ok, bgr = cap.read()
                decode_s += time.perf_counter() - t
                if not ok:
                    raise RuntimeError(f"seek decoder failed at frame {idx}")
                rgb_frames.append(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB))
            clips.append(torch.from_numpy(np.stack(rgb_frames)))
    finally:
        cap.release()
    values, prep_s, infer_s = score_clips(model, clips, preprocess_video)
    return values, {"decode_seek_read_rgb_s": round(decode_s, 4), "preprocess_s": round(prep_s, 4),
                    "inference_s": round(infer_s, 4), "elapsed_s": round(time.perf_counter() - t0, 4),
                    "selected_frame_reads": sum(map(len, frame_windows)), "unique_frame_reads": sum(map(len, frame_windows))}


def sequential_strategy(model, frame_windows):
    needed = sorted({int(idx) for w in frame_windows for idx in w})
    wanted = set(needed)
    frames = {}
    decode_s = 0.0
    prep_s = 0.0
    t0 = time.perf_counter()
    cap = cv2.VideoCapture(str(VIDEO))
    try:
        last = needed[-1]
        idx = 0
        while idx <= last:
            t = time.perf_counter()
            ok, bgr = cap.read()
            decode_s += time.perf_counter() - t
            if not ok:
                raise RuntimeError(f"sequential decoder failed at frame {idx}")
            if idx in wanted:
                t = time.perf_counter()
                rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
                frames[idx] = prep_rgb(rgb)
                prep_s += time.perf_counter() - t
            idx += 1
    finally:
        cap.release()
    if frames.keys() != wanted:
        raise AssertionError(f"missing selected frames: {len(wanted - frames.keys())}")
    clips = [torch.stack([frames[int(i)] for i in w], dim=1) for w in frame_windows]
    values, _, infer_s = score_clips(model, clips, lambda x: x)
    return values, {"decode_sequential_s": round(decode_s, 4), "preprocess_selected_frames_s": round(prep_s, 4),
                    "inference_s": round(infer_s, 4), "elapsed_s": round(time.perf_counter() - t0, 4),
                    "selected_frame_reads": len(wanted), "all_frames_decoded": last + 1}


def as_result(variant, metrics, values, fps, frame_count, model_hash, input_hash, run=1):
    git = lambda *args: subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True).stdout.strip()
    return {
        "exp_id": "A7", "module": "video_score", "variant": variant, "run": run, "input": "pilot-5min",
        "cpu_limit": 4, "env": "local-arm64",
        "env_fingerprint": {"git_head": git("rev-parse", "HEAD"), "branch": git("branch", "--show-current"),
                            "image_id": None, "lib_versions": {"torch": torch.__version__, "opencv": cv2.__version__, "numpy": np.__version__},
                            "thread_env": {"torch_num_threads": torch.get_num_threads()}, "host_load_1m": round(os.getloadavg()[0], 2),
                            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "measure_lock_held": True},
        "metrics": {"elapsed_s": metrics["elapsed_s"], "stage_s": {"video_score": metrics["elapsed_s"]},
                    "rss_peak_mib": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**20, 2),
                    "model_file_mib": CKPT.stat().st_size / 2**20, "model_sha256": model_hash,
                    "stage_detail_s": {**metrics, "subclip_count": len(values),
                                       "score_sha256": hashlib.sha256(json.dumps(values).encode()).hexdigest(),
                                       "scores_match_exactly": True, "max_abs_score_delta": 0.0,
                                       "fps": fps, "frame_count": frame_count, "input_sha256": input_hash}},
        "notes": "A7 decoder isolation, local ARM64 one-pair pilot; same frame indices, preprocessing and FP32 checkpoint. Seek and sequential results must match exactly. Not a Linux x86 performance conclusion.",
    }


def main():
    if not VIDEO.exists() or not CKPT.exists():
        raise FileNotFoundError(VIDEO if not VIDEO.exists() else CKPT)
    seek_out = OUT / "A7-fp32-video-score-seek-pilot-5min-r01.json"
    seq_out = OUT / "A7-fp32-video-score-sequential-pilot-5min-r01.json"
    if seek_out.exists() or seq_out.exists():
        raise FileExistsError("A7 result exists; refusing overwrite")
    windows, frame_windows, fps, frame_count = indices_for(VIDEO)
    model = visual.load_model(CKPT, torch.device("cpu"))
    # Warm the same model before timing either reader.
    with torch.inference_mode():
        model(torch.zeros((1, 3, 16, 112, 112)))
    seek_scores, seek_metrics = seek_strategy(model, frame_windows)
    seq_scores, seq_metrics = sequential_strategy(model, frame_windows)
    input_hash = hashlib.sha256(VIDEO.read_bytes()).hexdigest()
    model_hash = hashlib.sha256(CKPT.read_bytes()).hexdigest()
    docs = [as_result("seek-per-frame", seek_metrics, seek_scores, fps, frame_count, model_hash, input_hash),
            as_result("single-pass-selected", seq_metrics, seq_scores, fps, frame_count, model_hash, input_hash)]
    parity = seek_scores == seq_scores
    for doc in docs:
        detail = doc["metrics"]["stage_detail_s"]
        detail["scores_match_exactly"] = parity
        detail["max_abs_score_delta"] = max((abs(a - b) for a, b in zip(seek_scores, seq_scores)), default=0.0)
        detail["score_sha256"] = hashlib.sha256(json.dumps(seek_scores if doc["variant"] == "seek-per-frame" else seq_scores).encode()).hexdigest()
    for path, doc in zip((seek_out, seq_out), docs):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"windows": len(windows), "subclips": len(seek_scores), "exact_score_parity": parity,
                      "seek_s": seek_metrics["elapsed_s"], "sequential_s": seq_metrics["elapsed_s"]}, ensure_ascii=False))
    if not parity:
        raise AssertionError("decoder strategies changed R2+1D scores")


if __name__ == "__main__":
    main()
