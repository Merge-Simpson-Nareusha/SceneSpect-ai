"""One-time, fixed-threshold label audit for the frozen R(2+1)D ONNX candidates."""
import hashlib
import json
import os
import sys
import time
from pathlib import Path

os.environ["OMP_NUM_THREADS"] = "2"
os.environ["MKL_NUM_THREADS"] = "2"

import numpy as np
import onnxruntime as ort
import torch
import cv2

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
DATA = ROOT / "data/rwf2000/extracted/RWF-2000/val"
MODELS = ROOT / "runs/quantization/r2plus1d"
OUT = ROOT / "docs/reports/261127-03-r2plus1d-rwf2000-official-val-once.json"
PROGRESS = OUT.with_suffix(".progress.jsonl")
ACCURACY_DIR = ROOT / "docs/reports/261124-11-quantization-experiments/accuracy/r2plus1d"
CANDIDATES = {
    "onnx-fp32": "r2plus1d18-fp32.onnx",
    "onnx-int8-dynamic": "r2plus1d18-dynamic.onnx",
    "onnx-int8-static-qdq-pc": "r2plus1d18-static-pc.onnx",
}
LABEL_DIRS = {"Val_NonFight": 0, "Val_Fight": 1}


def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def probability(logits):
    z = logits.astype(np.float64) - logits.max()
    exp = np.exp(z)
    return float(exp[1] / exp.sum())


def main():
    row_paths = [ACCURACY_DIR / f"B1.1-rwf2000-official-val-{name}.json" for name in CANDIDATES]
    if OUT.exists() or any(path.exists() for path in row_paths):
        raise SystemExit(f"one-time result already exists; refusing overwrite: {OUT}")
    rows = [(p, label) for folder, label in LABEL_DIRS.items()
            for p in sorted((DATA / folder).glob("*.avi"))]
    rows.sort(key=lambda x: x[0].relative_to(DATA).as_posix())
    assert len(rows) == 400 and len({p for p, _ in rows}) == 400
    assert sum(label for _, label in rows) == 200
    assert all(p.is_file() for p, _ in rows)

    manifest_text = "".join(f"{label}\t{p.relative_to(DATA).as_posix()}\n" for p, label in rows)
    manifest_sha = hashlib.sha256(manifest_text.encode()).hexdigest()
    completed = {}
    if PROGRESS.exists():
        for line in PROGRESS.read_text(encoding="utf-8").splitlines():
            if line:
                item = json.loads(line)
                if item["manifest_sha256"] != manifest_sha:
                    raise SystemExit("progress file belongs to a different manifest")
                completed[item["path"]] = item

    torch.set_num_threads(2)
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    options.inter_op_num_threads = 1
    sessions = {
        name: ort.InferenceSession(str(MODELS / filename), options, providers=["CPUExecutionProvider"])
        for name, filename in CANDIDATES.items()
    }
    input_names = {name: session.get_inputs()[0].name for name, session in sessions.items()}
    from fusion import visual
    from r2plus1d_training.video import preprocess_video

    started = time.time()
    with PROGRESS.open("a", encoding="utf-8") as progress:
        for index, (path, label) in enumerate(rows, 1):
            rel = path.relative_to(DATA).as_posix()
            if rel in completed:
                continue
            item = {"path": rel, "label": label, "manifest_sha256": manifest_sha}
            try:
                meta = visual.probe_video(path)
                windows = visual.sample_windows(0, meta["frame_count"] - 1, visual.stride_for(meta["fps"]))
                cap = cv2.VideoCapture(str(path))
                window_scores = {name: [] for name in sessions}
                try:
                    for indices in windows:
                        frames = visual._read_frames(cap, indices)
                        if frames is None:
                            raise RuntimeError(f"frame decode failed at {indices[0]}")
                        clip = preprocess_video(frames).unsqueeze(0).numpy()
                        for name, session in sessions.items():
                            logits = session.run(None, {input_names[name]: clip})[0][0]
                            window_scores[name].append(probability(logits))
                finally:
                    cap.release()
                item["subclips"] = len(windows)
                item["scores"] = {name: max(scores) for name, scores in window_scores.items()}
            except Exception as exc:
                item["error"] = f"{type(exc).__name__}: {exc}"
            progress.write(json.dumps(item, ensure_ascii=False) + "\n")
            progress.flush()
            completed[rel] = item
            if index % 25 == 0 or index == len(rows):
                print(f"processed {index}/{len(rows)}; elapsed={time.time() - started:.1f}s", flush=True)

    items = [completed[p.relative_to(DATA).as_posix()] for p, _ in rows]
    successful = [item for item in items if "scores" in item]
    labels = [item["label"] for item in successful]
    from r2plus1d_training.train import _classification_metrics

    candidates = {}
    for name in CANDIDATES:
        scores = [item["scores"][name] for item in successful]
        candidates[name] = _classification_metrics(labels, scores, threshold=0.5)
    reference = [item["scores"]["onnx-fp32"] for item in successful]
    for name in CANDIDATES:
        if name == "onnx-fp32":
            continue
        scores = [item["scores"][name] for item in successful]
        delta = np.asarray(scores) - np.asarray(reference)
        candidates[name]["vs_onnx_fp32"] = {
            "pearson": float(np.corrcoef(reference, scores)[0, 1]),
            "mae": float(np.abs(delta).mean()),
            "p95_abs_delta": float(np.percentile(np.abs(delta), 95)),
            "max_abs_delta": float(np.abs(delta).max()),
            "flip_at_0.5": int(np.count_nonzero((np.asarray(reference) >= 0.5) != (np.asarray(scores) >= 0.5))),
            "flip_rate": float(np.mean((np.asarray(reference) >= 0.5) != (np.asarray(scores) >= 0.5))),
        }

    model_files = {
        name: {"path": f"runs/quantization/r2plus1d/{filename}",
              "sha256": sha256(MODELS / filename),
              "size_bytes": (MODELS / filename).stat().st_size}
        for name, filename in CANDIDATES.items()
    }
    result = {
        "exp_id": "B1.1-RWF-VAL-ONCE",
        "protocol": "official held-out validation; one pass; no threshold tuning",
        "input": {"dataset": "RWF-2000 official val", "manifest_sha256": manifest_sha,
                  "rows": len(rows), "successful": len(successful), "failed": len(items) - len(successful),
                  "labels": {"non_violent": sum(item["label"] == 0 for item in successful),
                             "violent": sum(item["label"] == 1 for item in successful)}},
        "threshold": {"value": 0.5, "source": "existing fixed default; not tuned on this split"},
        "environment": {"device": "CPU", "torch": torch.__version__, "onnxruntime": ort.__version__,
                        "intra_op_threads": 2, "inter_op_threads": 1},
        "models": model_files,
        "metrics": candidates,
        "items": [{k: v for k, v in item.items() if k != "manifest_sha256"} for item in items],
        "failures": [{"path": item["path"], "error": item["error"]} for item in items if "error" in item],
        "complete": len(successful) == len(rows),
    }
    temporary = OUT.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")
    temporary.replace(OUT)
    if result["complete"]:
        for name, path in zip(CANDIDATES, row_paths):
            metrics = candidates[name]
            accuracy = {key: value for key, value in metrics.items() if isinstance(value, (int, float))}
            if name != "onnx-fp32":
                delta = metrics["vs_onnx_fp32"]
                accuracy.update({"subclip_pearson": delta["pearson"], "subclip_mae": delta["mae"],
                                 "flip_at_0.5": delta["flip_at_0.5"], "flip_rate": delta["flip_rate"]})
            row = {"exp_id": "B1.1", "module": "video_score", "variant": name, "run": 1,
                   "input": "rwf2000-official-val", "env": "local-arm64", "accuracy": accuracy,
                   "notes": "독립 RWF-2000 공식 validation 400개; threshold 0.5 고정, 이 split으로 threshold tuning 안 함. clip-level FP32 비교."}
            row_tmp = path.with_suffix(".json.tmp")
            row_tmp.write_text(json.dumps(row, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")
            row_tmp.replace(path)
    print(json.dumps({"saved": str(OUT), "complete": result["complete"],
                      "successful": len(successful), "failed": len(items) - len(successful),
                      "metrics": candidates}, ensure_ascii=False, allow_nan=False), flush=True)


if __name__ == "__main__":
    main()
