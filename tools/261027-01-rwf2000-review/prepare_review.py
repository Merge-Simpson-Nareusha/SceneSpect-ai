#!/usr/bin/env python3
"""Prepare an R(2+1)D-18 error-only video review page and grouped split."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import cv2
import numpy as np
import torch
from sklearn.model_selection import StratifiedGroupKFold

from r2plus1d_training.model import build_model
from r2plus1d_training.video import preprocess_video


DATA_ROOT = ROOT / "data/rwf2000/extracted/RWF-2000"
SOURCE_MANIFEST = ROOT / "runs/r2plus1d/261020-01-r2plus1d-next-steps/train-validation-manifest.jsonl"
YOLO_RESULTS = ROOT / "runs/yolo26-pose/261024-04-yolo26-pose-rwf2000-validation/run-local-cpu/RESULT-validation.json"
CHECKPOINT = ROOT / "runs/r2plus1d/261024-03-rwf2000-a100-training-report/best.pt"
OUT = ROOT / "docs/reports/261109-02-rwf2000-error-review"
THRESHOLD = 0.5
SEED = 42


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source_group(path: str) -> str:
    return re.sub(r"_\d+(?=\.avi$)", "", Path(path).name)


def make_group_split(rows: list[dict]) -> tuple[list[dict], dict]:
    groups = [source_group(row["path"]) for row in rows]
    labels = [row["label"] for row in rows]
    train_ids, val_ids = next(
        StratifiedGroupKFold(n_splits=10, shuffle=True, random_state=SEED).split(rows, labels, groups)
    )
    train_id_set = set(train_ids)
    train_groups = {groups[i] for i in train_ids}
    val_groups = {groups[i] for i in val_ids}
    if train_groups & val_groups:
        raise RuntimeError("group split leaked source groups")
    grouped = []
    for i, row in enumerate(rows):
        item = dict(row)
        item["split"] = "train" if i in train_id_set else "validation"
        item["source_group"] = groups[i]
        grouped.append(item)
    meta = {
        "seed": SEED,
        "method": "StratifiedGroupKFold(n_splits=10, shuffle=True)",
        "group_key": "filename stem after removing trailing _<digits>.avi; global across class folders",
        "rows": len(grouped),
        "train_rows": len(train_ids),
        "validation_rows": len(val_ids),
        "train_groups": len(train_groups),
        "validation_groups": len(val_groups),
        "group_overlap": len(train_groups & val_groups),
        "validation_labels": {
            label: sum(grouped[i]["label"] == label for i in val_ids)
            for label in sorted(set(labels))
        },
    }
    (OUT / "grouped-train-validation-manifest.jsonl").write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in grouped), encoding="utf-8"
    )
    (OUT / "group-split-metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return grouped, meta


def decode_rgb(path: Path) -> torch.Tensor:
    capture = cv2.VideoCapture(str(path))
    frames = []
    try:
        while True:
            ok, frame = capture.read()
            if not ok:
                break
            frames.append(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
    finally:
        capture.release()
    if not frames:
        raise RuntimeError("video decode returned no frames")
    return preprocess_video(torch.from_numpy(np.stack(frames)))


def predict_row(model: torch.nn.Module, path: Path, device: torch.device) -> float:
    clip = decode_rgb(path).unsqueeze(0).to(device)
    with torch.inference_mode():
        return float(torch.softmax(model(clip), dim=1)[0, 1].cpu())


def category(label: int, predicted: int) -> str:
    return "FN" if label == 1 and predicted == 0 else "FP" if label == 0 and predicted == 1 else "TP" if label == 1 else "TN"


def main() -> None:
    rows = read_jsonl(SOURCE_MANIFEST)
    validation = [row for row in rows if row["split"] == "validation"]
    if len(rows) != 1600 or len(validation) != 160:
        raise RuntimeError(f"unexpected manifest size: {len(rows)} total, {len(validation)} validation")
    missing = [row["path"] for row in validation if not (DATA_ROOT / row["path"]).is_file()]
    if missing:
        raise FileNotFoundError(f"{len(missing)} validation videos missing: {missing[:5]}")

    yolo = {row["path"]: row for row in json.loads(YOLO_RESULTS.read_text(encoding="utf-8"))["predictions"]}
    val_paths = {row["path"] for row in validation}
    if set(yolo) != val_paths:
        raise RuntimeError("YOLO prediction paths do not exactly match the R(2+1)D validation paths")

    _, split_meta = make_group_split(rows)
    checkpoint = torch.load(CHECKPOINT, map_location="cpu", weights_only=False)
    model = build_model(pretrained=False)
    model.load_state_dict(checkpoint["model"])
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model.to(device).eval()

    records = []
    failures = []
    for index, row in enumerate(validation, 1):
        try:
            score = predict_row(model, DATA_ROOT / row["path"], device)
        except Exception as exc:
            failures.append({"path": row["path"], "error": str(exc)})
            continue
        label_id = 1 if row["label"] == "violent" else 0
        pred = int(score >= THRESHOLD)
        records.append({
            "path": row["path"],
            "label": label_id,
            "label_name": row["label"],
            "score": score,
            "pred": pred,
            "category": category(label_id, pred),
            "yolo_score": yolo[row["path"]]["score"],
            "yolo_pred": yolo[row["path"]]["pred"],
        })
        print(f"[{index}/{len(validation)}] {row['path']}", flush=True)

    errors = [row for row in records if row["category"] in {"FN", "FP"}]
    media_dir = OUT / "media"
    media_dir.mkdir(exist_ok=True)
    for row in errors:
        media_name = hashlib.sha256(row["path"].encode()).hexdigest()[:20] + ".mp4"
        target = media_dir / media_name
        source = DATA_ROOT / row["path"]
        subprocess.run([
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(source),
            "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "24",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(target),
        ], check=True)
        row["media"] = f"media/{media_name}"

    output = {
        "model": "R(2+1)D-18",
        "checkpoint": str(CHECKPOINT.relative_to(ROOT)),
        "checkpoint_sha256": sha256(CHECKPOINT),
        "checkpoint_stage": checkpoint.get("stage"),
        "checkpoint_epoch": checkpoint.get("epoch"),
        "checkpoint_manifest_sha256": checkpoint.get("manifest_sha256"),
        "source_manifest_sha256": sha256(SOURCE_MANIFEST),
        "yolo_results_sha256": sha256(YOLO_RESULTS),
        "threshold": THRESHOLD,
        "device": str(device),
        "validation_total": len(validation),
        "evaluated": len(records),
        "category_counts": {name: sum(row["category"] == name for row in records) for name in ("TP", "FP", "TN", "FN")},
        "decode_failures": failures,
        "group_split": split_meta,
        "records": errors,
    }
    serialized = json.dumps(output, ensure_ascii=False, indent=2)
    (OUT / "review-data.json").write_text(serialized + "\n", encoding="utf-8")
    (OUT / "review-data.js").write_text("window.REVIEW_DATA = " + serialized + ";\n", encoding="utf-8")
    print(json.dumps({"evaluated": len(records), "decode_failures": len(failures),
                      "false_negatives": sum(r["category"] == "FN" for r in errors),
                      "false_positives": sum(r["category"] == "FP" for r in errors),
                      "device": str(device)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
