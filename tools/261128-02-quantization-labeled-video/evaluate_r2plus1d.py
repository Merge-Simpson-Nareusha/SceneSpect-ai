"""Fixed-threshold external evaluation of frozen R(2+1)D candidates."""
import argparse
import csv
import hashlib
import json
import os
import platform
import subprocess
import sys
import time
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "2")
os.environ.setdefault("MKL_NUM_THREADS", "2")
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import cv2
import numpy as np
import onnxruntime as ort
import torch

from fusion import visual
from r2plus1d_training.train import _classification_metrics
from r2plus1d_training.video import preprocess_video

MODELS = ROOT / "runs/quantization/r2plus1d"
CKPT = ROOT / "gpu-bundle/multimodal-fusion/models/r2plus1d18/best_randomsplit.pt"
CANDIDATES = {
    "torch-fp32": None,
    "onnx-fp32": "r2plus1d18-fp32.onnx",
    "onnx-int8-dynamic": "r2plus1d18-dynamic.onnx",
    "onnx-int8-static-qdq-pc": "r2plus1d18-static-pc.onnx",
}


def sha256(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def load_rows(manifest, dataset_root, view):
    rows = []
    with manifest.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if view and row.get("view") and row["view"] != view:
                continue
            row["label"] = int(row["label"])
            path = dataset_root / row["path"]
            if row["label"] not in (0, 1) or not path.is_file():
                raise ValueError(f"invalid manifest row: {row}")
            if sha256(path) != row["sha256"]:
                raise ValueError(f"SHA-256 mismatch: {row['path']}")
            row["absolute_path"] = str(path)
            rows.append(row)
    assert rows and {row["label"] for row in rows} == {0, 1}
    return rows


def probability(logits):
    logits = np.asarray(logits, dtype=np.float64)
    exp = np.exp(logits - logits.max())
    return float(exp[1] / exp.sum())


def run(args):
    args.manifest = args.manifest.resolve()
    args.dataset_root = args.dataset_root.resolve()
    args.output = args.output.resolve()
    rows = load_rows(args.manifest, args.dataset_root, args.view)
    torch.set_num_threads(2)
    model = visual.load_model(str(CKPT), "cpu")
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    options.inter_op_num_threads = 1
    sessions = {name: ort.InferenceSession(str(MODELS / filename), options, providers=["CPUExecutionProvider"])
                for name, filename in CANDIDATES.items() if filename}
    input_names = {name: session.get_inputs()[0].name for name, session in sessions.items()}
    # Warm each runtime once on an unscored sample; this is not used to tune parameters.
    probe = rows[0]
    meta = visual.probe_video(probe["absolute_path"])
    first_window = visual.sample_windows(0, meta["frame_count"] - 1, visual.stride_for(meta["fps"]))[0]
    cap = cv2.VideoCapture(probe["absolute_path"])
    try:
        frames = visual._read_frames(cap, first_window)
    finally:
        cap.release()
    if frames is None:
        raise RuntimeError(f"warmup decode failed: {probe['path']}")
    warm_clip = preprocess_video(frames).unsqueeze(0).numpy()
    with torch.inference_mode():
        model(torch.from_numpy(warm_clip))
    for name, session in sessions.items():
        session.run(None, {input_names[name]: warm_clip})

    items = []
    started = time.perf_counter()
    for i, row in enumerate(rows, 1):
        item = {key: row[key] for key in ("dataset", "source_group", "label", "class", "view", "path", "bytes", "sha256") if key in row}
        scores = {name: [] for name in CANDIDATES}
        seconds = {name: 0.0 for name in CANDIDATES}
        try:
            meta = visual.probe_video(row["absolute_path"])
            windows = visual.sample_windows(0, meta["frame_count"] - 1, visual.stride_for(meta["fps"]))
            cap = cv2.VideoCapture(row["absolute_path"])
            try:
                for indices in windows:
                    frames = visual._read_frames(cap, indices)
                    if frames is None:
                        raise RuntimeError(f"frame decode failed at frame {indices[0]}")
                    clip = preprocess_video(frames).unsqueeze(0).numpy()
                    t0 = time.perf_counter()
                    with torch.inference_mode():
                        logits = model(torch.from_numpy(clip)).cpu().numpy()[0]
                    seconds["torch-fp32"] += time.perf_counter() - t0
                    scores["torch-fp32"].append(probability(logits))
                    for name, session in sessions.items():
                        t0 = time.perf_counter()
                        logits = session.run(None, {input_names[name]: clip})[0][0]
                        seconds[name] += time.perf_counter() - t0
                        scores[name].append(probability(logits))
            finally:
                cap.release()
            item["subclips"] = len(windows)
            item["scores"] = {name: max(values) for name, values in scores.items()}
            item["inference_seconds"] = seconds
        except Exception as exc:
            item["error"] = f"{type(exc).__name__}: {exc}"
        items.append(item)
        if i % 25 == 0 or i == len(rows):
            print(f"{i}/{len(rows)} elapsed={time.perf_counter()-started:.1f}s", flush=True)

    successful = [item for item in items if "scores" in item]
    labels = [item["label"] for item in successful]
    metrics = {}
    ref = np.array([item["scores"]["onnx-fp32"] for item in successful])
    for name in CANDIDATES:
        scores = [item["scores"][name] for item in successful]
        metrics[name] = _classification_metrics(labels, scores, threshold=0.5)
        metrics[name]["balanced_accuracy"] = (metrics[name]["violent_recall"] + 1 - metrics[name]["false_positive_rate"]) / 2
        metrics[name]["mean_inference_seconds_per_video"] = float(np.mean([item["inference_seconds"][name] for item in successful])) if successful else None
        if name != "onnx-fp32":
            arr = np.asarray(scores)
            delta = np.abs(arr - ref)
            flips = int(np.count_nonzero((arr >= 0.5) != (ref >= 0.5)))
            metrics[name]["vs_onnx_fp32"] = {
                "pearson": float(np.corrcoef(ref, arr)[0, 1]) if ref.std() and arr.std() else None,
                "mae": float(delta.mean()), "flip_at_0.5": flips,
                "flip_rate": float(flips / len(arr)) if len(arr) else None,
            }

    model_files = {}
    for name, filename in CANDIDATES.items():
        path = CKPT if filename is None else MODELS / filename
        model_files[name] = {"path": str(path.relative_to(ROOT)), "bytes": path.stat().st_size, "sha256": sha256(path)}
    result = {
        "experiment": "R2+1D fixed-threshold external label evaluation",
        "protocol": "frozen models; threshold=0.5; no training, calibration, or threshold tuning on evaluation data",
        "dataset": str(args.manifest.relative_to(ROOT)),
        "manifest_sha256": sha256(args.manifest),
        "view_filter": args.view,
        "rows": len(rows), "successful": len(successful), "failed": len(items)-len(successful),
        "labels": {"non_violent": sum(x["label"] == 0 for x in successful), "violent": sum(x["label"] == 1 for x in successful)},
        "threshold": 0.5,
        "environment": {"os": platform.platform(), "machine": platform.machine(), "processor": platform.processor(),
                        "cpu_count": os.cpu_count(), "host_load_1m": os.getloadavg()[0],
                        "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                        "execution_image": os.environ.get("QUANT_EXECUTION_IMAGE", "host"),
                        "execution_platform": os.environ.get("QUANT_EXECUTION_PLATFORM", "host"),
                        "python": platform.python_version(),
                        "torch": torch.__version__, "onnxruntime": ort.__version__, "opencv": cv2.__version__,
                        "intra_op_threads": 2, "inter_op_threads": 1,
                        "git_head": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()},
        "models": model_files, "metrics": metrics, "items": items,
        "failures": [{"path": x["path"], "error": x["error"]} for x in items if "error" in x],
        "complete": len(successful) == len(rows),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    tmp = args.output.with_suffix(args.output.suffix + ".tmp")
    tmp.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    tmp.replace(args.output)
    print(json.dumps({"output": str(args.output), "rows": len(rows), "successful": len(successful),
                      "failed": len(items)-len(successful), "metrics": metrics}, ensure_ascii=False, allow_nan=False), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--dataset-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--view", default="", help="for paired-camera datasets, evaluate only this view")
    run(parser.parse_args())
