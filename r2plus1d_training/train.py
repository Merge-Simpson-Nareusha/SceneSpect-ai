from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
from pathlib import Path
from typing import Dict, List, Optional

import torch
from torch import nn
from torch.utils.data import DataLoader, Dataset

from .model import ACTION_LABELS, build_model
from .video import load_video_clip


# CONTRACT: non_violent=0, violent=1. fusion/visual.py가 softmax[:, 1]을 violent 점수로 쓰므로 순서를 바꾸면 안 된다.
LABEL_TO_INDEX = {"non_violent": 0, "violent": 1}


class ManifestVideoDataset(Dataset):
    def __init__(self, root: Path, manifest: Path, split: str) -> None:
        self.root = root.resolve()
        self.manifest = manifest
        self.rows = []
        with manifest.open("r", encoding="utf-8") as stream:
            for line_number, line in enumerate(stream, 1):
                row = json.loads(line)
                if row.get("split") != split:
                    continue
                label = row.get("label")
                if label not in LABEL_TO_INDEX:
                    raise ValueError("unsupported label at {}:{}: {}".format(manifest, line_number, label))
                path = (self.root / row["path"]).resolve()
                if self.root not in path.parents:
                    raise ValueError("manifest path escapes dataset root at line {}".format(line_number))
                self.rows.append((path, LABEL_TO_INDEX[label]))
        if not self.rows:
            raise ValueError("manifest has no rows for split {!r}".format(split))

    def __len__(self) -> int:
        return len(self.rows)

    def __getitem__(self, index: int):
        path, label = self.rows[index]
        try:
            return load_video_clip(path), label
        except Exception as exc:
            return None, "{}: {}".format(path, exc)


def collate_decodable(batch):
    valid = [(clip, label) for clip, label in batch if clip is not None]
    failures = [label for clip, label in batch if clip is None]
    if not valid:
        return None, None, failures
    clips, labels = zip(*valid)
    return torch.stack(clips), torch.tensor(labels, dtype=torch.long), failures


def _manifest_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _auc(labels: List[int], scores: List[float]) -> Optional[float]:
    positives = sum(labels)
    negatives = len(labels) - positives
    if not positives or not negatives:
        return None
    ordered = sorted(zip(scores, labels))
    rank_sum = 0.0
    index = 0
    while index < len(ordered):
        end = index + 1
        while end < len(ordered) and ordered[end][0] == ordered[index][0]:
            end += 1
        average_rank = (index + 1 + end) / 2.0
        rank_sum += average_rank * sum(label for _, label in ordered[index:end])
        index = end
    return (rank_sum - positives * (positives + 1) / 2.0) / (positives * negatives)


def _classification_metrics(labels: List[int], scores: List[float], threshold: float = 0.5) -> Dict[str, object]:
    positives = sum(labels)
    negatives = len(labels) - positives
    tp = fp = 0
    points = [(0.0, 0.0)]
    ordered = sorted(zip(scores, labels), reverse=True)
    index = 0
    while index < len(ordered):
        end = index + 1
        while end < len(ordered) and ordered[end][0] == ordered[index][0]:
            end += 1
        group = ordered[index:end]
        tp += sum(label for _, label in group)
        fp += len(group) - sum(label for _, label in group)
        points.append((tp / positives if positives else 0.0, tp / (tp + fp) if tp + fp else 1.0))
        index = end
    pr_auc = sum((r - prior_r) * (p + prior_p) / 2.0 for (prior_r, prior_p), (r, p) in zip(points, points[1:])) if positives else None
    predicted = [int(score >= threshold) for score in scores]
    tp = sum(p == 1 and y == 1 for p, y in zip(predicted, labels))
    fp = sum(p == 1 and y == 0 for p, y in zip(predicted, labels))
    tn = sum(p == 0 and y == 0 for p, y in zip(predicted, labels))
    fn = sum(p == 0 and y == 1 for p, y in zip(predicted, labels))
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    violent_f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    nonviolent_precision = tn / (tn + fn) if tn + fn else 0.0
    nonviolent_recall = tn / (tn + fp) if tn + fp else 0.0
    nonviolent_f1 = (2 * nonviolent_precision * nonviolent_recall / (nonviolent_precision + nonviolent_recall)
                     if nonviolent_precision + nonviolent_recall else 0.0)
    total = len(labels)
    return {"threshold": threshold, "tp": tp, "fp": fp, "tn": tn, "fn": fn,
            "violent_precision": precision, "violent_recall": recall, "violent_f1": violent_f1,
            "macro_f1": (violent_f1 + nonviolent_f1) / 2.0,
            "false_positive_rate": fp / (fp + tn) if fp + tn else 0.0,
            "pr_auc": pr_auc, "roc_auc": _auc(labels, scores),
            "accuracy": (tp + tn) / total if total else 0.0}


def _run_epoch(model, loader, device, optimizer=None, scaler=None, threshold=0.5):
    training = optimizer is not None
    model.train(training)
    loss_fn = nn.CrossEntropyLoss()
    total_loss = 0.0
    total = 0
    failures = []
    labels_seen: List[int] = []
    scores_seen: List[float] = []

    for clips, labels, bad in loader:
        failures.extend(bad)
        if clips is None:
            continue
        clips = clips.to(device, non_blocking=True)
        labels = labels.to(device, non_blocking=True)
        if training:
            optimizer.zero_grad(set_to_none=True)
        with torch.cuda.amp.autocast(enabled=device.type == "cuda"):
            logits = model(clips)
            loss = loss_fn(logits, labels)
        if training:
            scaler.scale(loss).backward()
            scaler.step(optimizer)
            scaler.update()
        count = int(labels.size(0))
        total_loss += float(loss.detach()) * count
        total += count
        probabilities = torch.softmax(logits.detach(), dim=1)[:, 1]
        labels_seen.extend(labels.detach().cpu().tolist())
        scores_seen.extend(probabilities.float().cpu().tolist())

    if not total:
        raise RuntimeError("no decodable videos in this epoch; check torchvision video decoding and the dataset")
    return {"loss": total_loss / total, "count": total, "decode_failures": failures,
            **_classification_metrics(labels_seen, scores_seen, threshold)}


def _save_checkpoint(path: Path, model, optimizer, scaler, stage, epoch, best_loss, history, args, digest):
    temporary = path.with_suffix(path.suffix + ".tmp")
    torch.save({
        "model": model.state_dict(),
        "optimizer": optimizer.state_dict(),
        "scaler": scaler.state_dict(),
        "stage": stage,
        "epoch": epoch,
        "best_validation_loss": best_loss,
        "history": history,
        "labels": ACTION_LABELS,
        "manifest_sha256": digest,
        "config": vars(args),
    }, temporary)
    temporary.replace(path)


def train(args) -> Dict[str, object]:
    random.seed(args.seed)
    torch.manual_seed(args.seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(args.seed)
    root = Path(args.data_root)
    manifest = Path(args.manifest)
    output = Path(args.output_dir)
    output.mkdir(parents=True, exist_ok=True)
    digest = _manifest_sha256(manifest)
    train_data = ManifestVideoDataset(root, manifest, "train")
    validation_data = ManifestVideoDataset(root, manifest, "validation")
    kwargs = {"num_workers": args.workers, "pin_memory": torch.cuda.is_available(), "collate_fn": collate_decodable}
    train_loader = DataLoader(train_data, batch_size=args.batch_size, shuffle=True, **kwargs)
    validation_loader = DataLoader(validation_data, batch_size=args.batch_size, shuffle=False, **kwargs)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = build_model(pretrained=not args.no_pretrained).to(device)
    scaler = torch.cuda.amp.GradScaler(enabled=device.type == "cuda")
    history = []
    best_loss = math.inf
    start_stage, start_epoch = "warmup", 1
    checkpoint = output / "last.pt"
    if args.resume and checkpoint.exists():
        saved = torch.load(checkpoint, map_location=device)
        if saved.get("manifest_sha256") != digest:
            raise ValueError("resume checkpoint manifest does not match the current manifest")
        model.load_state_dict(saved["model"])
        history = saved.get("history", [])
        best_loss = saved.get("best_validation_loss", math.inf)
        start_stage, start_epoch = saved["stage"], saved["epoch"] + 1

    stages = [("warmup", args.warmup_epochs, args.warmup_lr), ("fine_tune", args.epochs, args.learning_rate)]
    stale_epochs = 0
    for stage, count, learning_rate in stages:
        if stage == "warmup":
            for name, parameter in model.named_parameters():
                parameter.requires_grad = name.startswith("fc.")
        else:
            for parameter in model.parameters():
                parameter.requires_grad = True
        optimizer = torch.optim.AdamW((p for p in model.parameters() if p.requires_grad), lr=learning_rate)
        first_epoch = start_epoch if stage == start_stage else 1
        if stage == "warmup" and start_stage == "fine_tune":
            continue
        if args.resume and checkpoint.exists() and stage == start_stage:
            optimizer.load_state_dict(saved["optimizer"])
            scaler.load_state_dict(saved.get("scaler", {}))
        for epoch in range(first_epoch, count + 1):
            train_metrics = _run_epoch(model, train_loader, device, optimizer, scaler, args.threshold)
            with torch.no_grad():
                val_metrics = _run_epoch(model, validation_loader, device, threshold=args.threshold)
            record = {"stage": stage, "epoch": epoch, "train": train_metrics, "validation": val_metrics}
            history.append(record)
            current_loss = val_metrics["loss"]
            if current_loss < best_loss:
                best_loss = current_loss
                stale_epochs = 0
                _save_checkpoint(output / "best.pt", model, optimizer, scaler, stage, epoch, best_loss, history, args, digest)
            else:
                stale_epochs += 1
            _save_checkpoint(checkpoint, model, optimizer, scaler, stage, epoch, best_loss, history, args, digest)
            (output / "history.json").write_text(json.dumps(history, indent=2), encoding="utf-8")
            print(json.dumps(record, ensure_ascii=False, allow_nan=False), flush=True)
            if stage == "fine_tune" and stale_epochs >= args.patience:
                break
        start_stage, start_epoch = "fine_tune", 1
    return {"best_validation_loss": best_loss, "epochs_completed": len(history), "history": history}


def main() -> None:
    parser = argparse.ArgumentParser(description="Train torchvision R(2+1)D-18 on a JSONL RWF-2000 manifest")
    parser.add_argument("--data-root", required=True)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--batch-size", type=int, default=2)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--warmup-epochs", type=int, default=3)
    parser.add_argument("--epochs", type=int, default=20)
    parser.add_argument("--warmup-lr", type=float, default=1e-3)
    parser.add_argument("--learning-rate", type=float, default=1e-4)
    # ASSUMPTION: 기본 patience 2. A100 실행 보고서는 당시 5로 돌렸다.
    parser.add_argument("--patience", type=int, default=2)
    # ASSUMPTION: 0.5는 기본 고정값이며 validation으로 최적화한 값이 아니다.
    parser.add_argument("--threshold", type=float, default=0.5)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--no-pretrained", action="store_true")
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    result = train(args)
    print(json.dumps({"status": "complete", "best_validation_loss": result["best_validation_loss"],
                      "epochs_completed": result["epochs_completed"]}, allow_nan=False))


if __name__ == "__main__":
    main()
