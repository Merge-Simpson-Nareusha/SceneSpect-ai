#!/usr/bin/env python3
"""Export confirmed FiftyOne labels without modifying the candidate manifest."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import fiftyone as fo

from review_workflow import build_reviewed_manifest


DATASET_ROOT = Path(__file__).resolve().parents[1]
CANDIDATE_MANIFEST = DATASET_ROOT / "manifests" / "manifest.jsonl"
OUTPUT_MANIFEST = DATASET_ROOT / "manifests" / "reviewed_manifest.jsonl"
DATASET_NAME = "violence_candidate_clips"


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--reviewer", required=True, help="name recorded in the reviewed manifest")
    parser.add_argument("--output", type=Path, default=OUTPUT_MANIFEST)
    args = parser.parse_args()

    if not fo.dataset_exists(DATASET_NAME):
        parser.error(f"FiftyOne dataset does not exist: {DATASET_NAME}")

    dataset = fo.load_dataset(DATASET_NAME)
    candidates = read_jsonl(CANDIDATE_MANIFEST)
    reviews = {}
    for sample in dataset:
        ground_truth = sample.ground_truth.label if sample.ground_truth else None
        reviews[sample.clip_id] = {
            "ground_truth": ground_truth,
            "quality_flags": sample.quality_flags or [],
            "review_note": sample.review_note or "",
        }

    reviewed_at = datetime.now(timezone.utc).isoformat()
    exported, skipped = build_reviewed_manifest(
        candidates,
        reviews,
        reviewer=args.reviewer,
        reviewed_at=reviewed_at,
    )
    by_clip_id = {row["clip_id"]: row for row in exported}
    for sample in dataset:
        row = by_clip_id.get(sample.clip_id)
        label = sample.ground_truth.label if sample.ground_truth else "unreviewed"
        sample.review_status = row["review_status"] if row else label
        if row:
            sample.reviewer = args.reviewer
            sample.reviewed_at = datetime.fromisoformat(reviewed_at)
        sample.save()

    args.output.parent.mkdir(parents=True, exist_ok=True)
    temp_path = args.output.with_suffix(args.output.suffix + ".tmp")
    temp_path.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in exported),
        encoding="utf-8",
    )
    temp_path.replace(args.output)
    print(
        json.dumps(
            {"exported": len(exported), "skipped": skipped, "output": str(args.output)},
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
