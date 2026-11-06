from __future__ import annotations

import argparse
import hashlib
import sys
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

import cv2
import torch
from torch import nn

from artifact_store import ArtifactStore


VIDEO_EXTENSIONS = {".avi", ".mp4", ".mov", ".mkv", ".webm"}
MEAN = torch.tensor([0.43216, 0.394666, 0.37645]).view(1, 3, 1, 1)
STD = torch.tensor([0.22803, 0.22145, 0.216989]).view(1, 3, 1, 1)


def _class_label(name: str) -> tuple[int, str]:
    normalized = name.lower().replace("_", "").replace("-", "").replace(" ", "")
    if normalized.startswith("non") or "nonviolent" in normalized or "nonfight" in normalized or normalized == "normal":
        return 0, "non-violent"
    if "fight" in normalized or "violent" in normalized:
        return 1, "violent"
    raise ValueError(f"Unsupported RWF-2000 class directory: {name}")


def discover_rwf_samples(dataset_root: Path, split: str) -> list[dict]:
    split_root = Path(dataset_root) / split
    if not split_root.is_dir():
        raise FileNotFoundError(split_root)

    samples = []
    for class_root in sorted(path for path in split_root.iterdir() if path.is_dir()):
        label, label_name = _class_label(class_root.name)
        for path in sorted(path for path in class_root.rglob("*") if path.suffix.lower() in VIDEO_EXTENSIONS):
            samples.append(
                {
                    "path": str(path),
                    "label": label,
                    "label_name": label_name,
                    "split": split,
                }
            )
    if not samples:
        raise ValueError(f"No video clips found under {split_root}")
    return samples


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def current_git_commit() -> str | None:
    result = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        capture_output=True,
        text=True,
        check=False,
    )
    return result.stdout.strip() if result.returncode == 0 else None


def build_input_manifest(samples: list[dict]) -> list[dict]:
    manifest = []
    for sample in samples:
        path = Path(sample["path"])
        entry = dict(sample)
        entry["sha256"] = sha256_file(path)
        entry["size_bytes"] = path.stat().st_size
        manifest.append(entry)
    return manifest


def _safe_divide(numerator: int, denominator: int) -> float:
    return numerator / denominator if denominator else 0.0


def _f1(precision: float, recall: float) -> float:
    return _safe_divide(2 * precision * recall, precision + recall)


def _auroc(labels: list[int], scores: list[float]) -> float | None:
    positives = [score for label, score in zip(labels, scores) if label == 1]
    negatives = [score for label, score in zip(labels, scores) if label == 0]
    if not positives or not negatives:
        return None
    wins = sum(
        1.0 if positive > negative else 0.5 if positive == negative else 0.0
        for positive in positives
        for negative in negatives
    )
    return wins / (len(positives) * len(negatives))


def _auprc(labels: list[int], scores: list[float]) -> float | None:
    positive_count = sum(labels)
    if not positive_count:
        return None
    ranked = sorted(zip(scores, labels), reverse=True)
    true_positives = 0
    false_positives = 0
    previous_recall = 0.0
    area = 0.0
    for _, label in ranked:
        if label:
            true_positives += 1
        else:
            false_positives += 1
        recall = true_positives / positive_count
        precision = _safe_divide(true_positives, true_positives + false_positives)
        area += (recall - previous_recall) * precision
        previous_recall = recall
    return area


def binary_metrics(labels: list[int], scores: list[float], threshold: float = 0.5) -> dict:
    if len(labels) != len(scores) or not labels:
        raise ValueError("labels and scores must be non-empty and have equal length")

    predictions = [int(score >= threshold) for score in scores]
    tn = sum(label == 0 and prediction == 0 for label, prediction in zip(labels, predictions))
    fp = sum(label == 0 and prediction == 1 for label, prediction in zip(labels, predictions))
    fn = sum(label == 1 and prediction == 0 for label, prediction in zip(labels, predictions))
    tp = sum(label == 1 and prediction == 1 for label, prediction in zip(labels, predictions))

    nonviolent_precision = _safe_divide(tn, tn + fn)
    nonviolent_recall = _safe_divide(tn, tn + fp)
    violent_precision = _safe_divide(tp, tp + fp)
    violent_recall = _safe_divide(tp, tp + fn)
    nonviolent_f1 = _f1(nonviolent_precision, nonviolent_recall)
    violent_f1 = _f1(violent_precision, violent_recall)

    return {
        "count": len(labels),
        "threshold": threshold,
        "accuracy": _safe_divide(tp + tn, len(labels)),
        "balanced_accuracy": (nonviolent_recall + violent_recall) / 2,
        "macro_f1": (nonviolent_f1 + violent_f1) / 2,
        "per_class": {
            "non-violent": {
                "precision": nonviolent_precision,
                "recall": nonviolent_recall,
                "f1": nonviolent_f1,
            },
            "violent": {
                "precision": violent_precision,
                "recall": violent_recall,
                "f1": violent_f1,
            },
        },
        "confusion_matrix": [[tn, fp], [fn, tp]],
        "auroc": _auroc(labels, scores),
        "auprc": _auprc(labels, scores),
    }


def choose_threshold_for_recall(
    labels: list[int], scores: list[float], min_recall: float = 0.9
) -> float:
    if not 0 < min_recall <= 1:
        raise ValueError("min_recall must be in (0, 1]")
    if not any(labels):
        raise ValueError("calibration labels must contain a violent example")

    candidates = sorted(set(float(score) for score in scores), reverse=True)
    eligible = []
    for threshold in candidates:
        metrics = binary_metrics(labels, scores, threshold)
        recall = metrics["per_class"]["violent"]["recall"]
        if recall >= min_recall:
            precision = metrics["per_class"]["violent"]["precision"]
            eligible.append((precision, threshold))
    if not eligible:
        raise ValueError("No threshold satisfies the requested violent recall")
    return max(eligible)[1]


def _resize_center_crop(frame, size: int):
    resize_short_side = round(size * 128 / 112)
    height, width = frame.shape[:2]
    scale = resize_short_side / min(height, width)
    resized_width = max(size, round(width * scale))
    resized_height = max(size, round(height * scale))
    frame = cv2.resize(frame, (resized_width, resized_height), interpolation=cv2.INTER_LINEAR)
    top = (resized_height - size) // 2
    left = (resized_width - size) // 2
    return frame[top : top + size, left : left + size]


def decode_clip(path: Path, frames: int = 16, stride: int = 2, size: int = 112) -> tuple[torch.Tensor, dict]:
    capture = cv2.VideoCapture(str(path))
    if not capture.isOpened():
        raise ValueError(f"Unable to open video: {path}")

    frame_count = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = float(capture.get(cv2.CAP_PROP_FPS) or 0.0)
    required = (frames - 1) * stride + 1
    start = max((frame_count - required) // 2, 0)
    indices = [start + index * stride for index in range(frames)]
    decoded = []

    for index in indices:
        capture.set(cv2.CAP_PROP_POS_FRAMES, index)
        ok, frame = capture.read()
        if ok:
            frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            frame = _resize_center_crop(frame, size)
            decoded.append(torch.from_numpy(frame).permute(2, 0, 1).float() / 255.0)
    capture.release()

    if not decoded:
        raise ValueError(f"Unable to decode video: {path}")
    decoded_count = len(decoded)
    while len(decoded) < frames:
        decoded.append(decoded[-1].clone())

    clip = (torch.stack(decoded[:frames]) - MEAN) / STD
    return clip.permute(1, 0, 2, 3), {
        "source_frame_count": frame_count,
        "source_fps": fps,
        "sampled_frame_indices": indices,
        "padded_frames": max(0, frames - decoded_count),
    }


def load_binary_model(checkpoint: Path, device: torch.device) -> nn.Module:
    from torchvision.models.video import r2plus1d_18

    model = r2plus1d_18(weights=None)
    model.fc = nn.Linear(model.fc.in_features, 2)
    payload = torch.load(checkpoint, map_location=device)
    state_dict = payload.get("state_dict", payload.get("model_state_dict", payload))
    state_dict = {
        key.removeprefix("module."): value for key, value in state_dict.items()
    }
    model.load_state_dict(state_dict)
    return model.to(device).eval()


def evaluate(
    model: nn.Module,
    samples: list[dict],
    device: torch.device,
    batch_size: int = 4,
    frames: int = 16,
    stride: int = 2,
    size: int = 112,
    threshold: float = 0.5,
) -> tuple[list[dict], dict, dict]:
    if device.type == "cuda":
        torch.cuda.reset_peak_memory_stats(device)
    started = time.perf_counter()
    predictions = []
    labels = []
    scores = []

    with torch.inference_mode():
        for offset in range(0, len(samples), batch_size):
            batch_samples = samples[offset : offset + batch_size]
            tensors = []
            clip_metadata = []
            for sample in batch_samples:
                tensor, metadata = decode_clip(Path(sample["path"]), frames, stride, size)
                tensors.append(tensor)
                clip_metadata.append(metadata)

            logits = model(torch.stack(tensors).to(device))
            batch_scores = torch.softmax(logits, dim=1)[:, 1].detach().cpu().tolist()
            for sample, metadata, score in zip(batch_samples, clip_metadata, batch_scores):
                prediction = int(score >= threshold)
                labels.append(sample["label"])
                scores.append(score)
                predictions.append(
                    {
                        **sample,
                        "score": score,
                        "prediction": prediction,
                        "prediction_name": "violent" if prediction else "non-violent",
                        "clip": metadata,
                    }
                )

    if device.type == "cuda":
        torch.cuda.synchronize(device)
    elapsed = time.perf_counter() - started
    total_frames = len(samples) * frames
    runtime = {
        "sample_count": len(samples),
        "frame_count": total_frames,
        "elapsed_seconds": elapsed,
        "clips_per_second": len(samples) / elapsed if elapsed else 0.0,
        "frames_per_second": total_frames / elapsed if elapsed else 0.0,
        "peak_vram_bytes": torch.cuda.max_memory_allocated(device) if device.type == "cuda" else None,
    }
    return predictions, binary_metrics(labels, scores, threshold), runtime


def apply_threshold(predictions: list[dict], threshold: float) -> list[dict]:
    updated = []
    for prediction in predictions:
        label = int(prediction["score"] >= threshold)
        updated.append(
            {
                **prediction,
                "prediction": label,
                "prediction_name": "violent" if label else "non-violent",
            }
        )
    return updated


def run(args: argparse.Namespace) -> Path:
    device = torch.device(args.device)
    if device.type == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA was requested but is unavailable")

    dataset_root = Path(args.dataset_root)
    checkpoint = Path(args.checkpoint)
    samples = discover_rwf_samples(dataset_root, args.split)
    manifest = build_input_manifest(samples)
    model = load_binary_model(checkpoint, device)
    run_id = args.run_id or datetime.now(timezone.utc).strftime("r2plus1d-%Y%m%dT%H%M%SZ")
    store = ArtifactStore(Path(args.artifact_root) / run_id)

    selected_threshold = args.threshold
    threshold_source = "fixed_cli_threshold"
    calibration_manifest = None
    calibration_predictions = None
    calibration_metrics = None
    calibration_runtime = None
    if args.calibration_root:
        calibration_root = Path(args.calibration_root)
        calibration_samples = discover_rwf_samples(calibration_root, args.calibration_split)
        calibration_manifest = build_input_manifest(calibration_samples)
        raw_predictions, _, calibration_runtime = evaluate(
            model,
            calibration_samples,
            device,
            args.batch_size,
            args.frames,
            args.stride,
            args.size,
            0.5,
        )
        selected_threshold = choose_threshold_for_recall(
            [sample["label"] for sample in calibration_samples],
            [prediction["score"] for prediction in raw_predictions],
            args.min_recall,
        )
        calibration_predictions = apply_threshold(raw_predictions, selected_threshold)
        calibration_metrics = binary_metrics(
            [sample["label"] for sample in calibration_samples],
            [prediction["score"] for prediction in raw_predictions],
            selected_threshold,
        )
        threshold_source = "calibration_recall_constrained_precision"

    predictions, metrics, runtime = evaluate(
        model,
        samples,
        device,
        args.batch_size,
        args.frames,
        args.stride,
        args.size,
        selected_threshold,
    )

    store.save_json("input_manifest.json", manifest)
    store.save_json("predictions.json", predictions)
    store.save_json("metrics.json", metrics)
    if calibration_manifest is not None:
        store.save_json("calibration_input_manifest.json", calibration_manifest)
        store.save_json("calibration_predictions.json", calibration_predictions)
        store.save_json("calibration_metrics.json", calibration_metrics)
    store.save_json(
        "run_metadata.json",
        {
            "run_id": run_id,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "code_commit": current_git_commit(),
            "model": "torchvision.r2plus1d_18",
            "checkpoint": str(checkpoint),
            "checkpoint_sha256": sha256_file(checkpoint),
            "dataset_root": str(dataset_root),
            "split": args.split,
            "configuration": {
                "device": str(device),
                "batch_size": args.batch_size,
                "frames": args.frames,
                "stride": args.stride,
                "size": args.size,
                "threshold": selected_threshold,
                "threshold_source": threshold_source,
                "minimum_violent_recall": args.min_recall if args.calibration_root else None,
                "calibration_split": args.calibration_split if args.calibration_root else None,
            },
            "environment": {
                "python": sys.version,
                "torch": torch.__version__,
                "cuda": torch.version.cuda,
            },
            "runtime": runtime,
            "calibration_runtime": calibration_runtime,
        },
    )
    return store.root


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Evaluate a binary R(2+1)D-18 checkpoint on RWF-2000.")
    parser.add_argument("--dataset-root", required=True, type=Path)
    parser.add_argument("--checkpoint", required=True, type=Path)
    parser.add_argument("--artifact-root", default=Path("artifacts/r2plus1d"), type=Path)
    parser.add_argument("--split", default="test")
    parser.add_argument("--device", default="cuda")
    parser.add_argument("--batch-size", default=4, type=int)
    parser.add_argument("--frames", default=16, type=int)
    parser.add_argument("--stride", default=2, type=int)
    parser.add_argument("--size", default=112, type=int)
    parser.add_argument("--threshold", default=0.5, type=float)
    parser.add_argument("--calibration-root", type=Path)
    parser.add_argument("--calibration-split")  # 필수(--calibration-root와 함께): test로 threshold를 고르면 평가 누수
    parser.add_argument("--min-recall", default=0.9, type=float)
    parser.add_argument("--run-id")
    args = parser.parse_args()
    if args.calibration_root and not args.calibration_split:
        parser.error("--calibration-root에는 --calibration-split이 필요합니다 (보통 validation, test는 threshold 선택에 쓰지 않는다)")
    return args


if __name__ == "__main__":
    print(run(parse_args()))
