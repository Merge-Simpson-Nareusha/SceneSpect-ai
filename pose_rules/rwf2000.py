"""Evaluate YOLO26 pose rules on the RWF-2000 train/validation manifest."""
import argparse
import hashlib
import json
from pathlib import Path

from .cache import load_or_extract
from .classify import score_clip
from .config import Config
from .evaluate import metrics
from .tune import sweep


LABELS = {"non_violent": 0, "violent": 1}


def load_rows(manifest, root, split):
    rows = []
    for line_no, line in enumerate(Path(manifest).read_text(encoding="utf-8").splitlines(), 1):
        row = json.loads(line)
        if row.get("split") != split:
            continue
        label = LABELS.get(row.get("label"))
        if label is None:
            raise ValueError("unsupported label at line {}: {}".format(line_no, row.get("label")))
        path = Path(root) / row["path"]
        if not path.is_file():
            raise FileNotFoundError("manifest video missing: {}".format(path))
        rows.append((row, label, path))
    if not rows:
        raise ValueError("manifest has no {} rows".format(split))
    return rows


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def run(root, manifest, model, out, device="0", tune_split="train", eval_split="validation", cache_dir=None):
    root, manifest, out = Path(root), Path(manifest), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    cache_dir = Path(cache_dir) if cache_dir else out / "pose_cache"
    base = Config()
    all_clips, failures = {}, {}
    for split in (tune_split, eval_split):
        rows = load_rows(manifest, root, split)
        clips, bad = [], []
        for index, (row, label, path) in enumerate(rows, 1):
            try:
                frames, dt = load_or_extract(path, model, cache_dir, base.target_fps, device)
                clips.append((label, frames, dt, row))
            except Exception as exc:
                bad.append({"path": row["path"], "error": str(exc)})
            if index % 50 == 0 or index == len(rows):
                print("{}: {}/{} decoded={}, failed={}".format(split, index, len(rows), len(clips), len(bad)), flush=True)
        if not clips:
            raise RuntimeError("no decodable {} videos".format(split))
        all_clips[split], failures[split] = clips, bad

    tuned = sweep([(label, frames, dt) for label, frames, dt, _ in all_clips[tune_split]], base)
    _, _, best_cfg, train_metrics = tuned[0]
    eval_clips = all_clips[eval_split]
    eval_scores = [score_clip(frames, dt, best_cfg)[0] for _, frames, dt, _ in eval_clips]
    eval_labels = [label for label, _, _, _ in eval_clips]
    eval_metrics = metrics(eval_labels, eval_scores, best_cfg)
    predictions = [{"path": row["path"], "label": label, "score": float(score),
                    "pred": int(score >= best_cfg.tau)}
                   for (label, _, _, row), score in zip(eval_clips, eval_scores)]
    result = {
        "model": Path(model).name, "model_sha256": sha256(model),
        "manifest": manifest.name, "manifest_sha256": sha256(manifest),
        "dataset_root": str(root), "tune_split": tune_split, "eval_split": eval_split,
        "tune_count": len(all_clips[tune_split]), "eval_count": len(eval_clips),
        "decode_failures": failures,
        "selected_config": vars(best_cfg), "tune_metrics": train_metrics,
        "metrics": eval_metrics, "predictions": predictions,
        "top5_train_configs": [{"f1": f1, "recall": recall, "config": vars(cfg)}
                               for f1, recall, cfg, _ in tuned[:5]],
    }
    (out / "RESULT-validation.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    (out / "RUN-METADATA.json").write_text(json.dumps({"device": device, "target_fps": base.target_fps,
        "tune_split": tune_split, "eval_split": eval_split, "grid_size": len(tuned),
        "train_rows": len(load_rows(manifest, root, tune_split)),
        "validation_rows": len(load_rows(manifest, root, eval_split))}, indent=2), encoding="utf-8")
    print(json.dumps({"selected_config": vars(best_cfg), "metrics": eval_metrics,
                      "decode_failures": {k: len(v) for k, v in failures.items()}}, ensure_ascii=False, indent=2))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-root", required=True)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--device", default="0")
    args = parser.parse_args()
    run(args.data_root, args.manifest, args.model, args.out, args.device)
