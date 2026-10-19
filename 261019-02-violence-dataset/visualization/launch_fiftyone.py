"""Launch FiftyOne for the real local candidate video clips."""

from __future__ import annotations

import json
import hashlib
from pathlib import Path

import fiftyone as fo


DATASET_ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = DATASET_ROOT / "manifests" / "manifest.jsonl"
DATASET_NAME = "violence_candidate_clips"
PORT = 5151
MANIFEST_SHA256 = hashlib.sha256(MANIFEST_PATH.read_bytes()).hexdigest()


def read_manifest() -> list[dict]:
    records = [json.loads(line) for line in MANIFEST_PATH.read_text().splitlines()]
    missing = [record["file_path"] for record in records if not (DATASET_ROOT / record["file_path"]).is_file()]
    if missing:
        raise FileNotFoundError(f"Missing media files: {missing[:3]}")
    return records


def build_dataset(records: list[dict]) -> fo.Dataset:
    if fo.dataset_exists(DATASET_NAME):
        dataset = fo.load_dataset(DATASET_NAME)
        if len(dataset) == len(records) and dataset.info.get("manifest_sha256") == MANIFEST_SHA256:
            return dataset
        fo.delete_dataset(DATASET_NAME)

    dataset = fo.Dataset(DATASET_NAME, persistent=True)
    dataset.info["manifest_sha256"] = MANIFEST_SHA256
    dataset.save()
    samples = []
    for record in records:
        label_name = "violent" if record["label"] == 1 else "non_violent"
        sample = fo.Sample(filepath=str((DATASET_ROOT / record["file_path"]).resolve()))
        sample["clip_id"] = record["clip_id"]
        sample["source_video_id"] = record["source_video_id"]
        sample["candidate_label"] = fo.Classification(label=label_name)
        sample["label_id"] = record["label"]
        sample["split"] = record["split"]
        sample["source_group"] = record["source_group"]
        sample["review_status"] = record["review_status"]
        sample["start_sec"] = record["start_sec"]
        sample["end_sec"] = record["end_sec"]
        sample["duration_sec"] = record["duration_sec"]
        sample["fps"] = record["fps"]
        samples.append(sample)
    dataset.add_samples(samples)
    return dataset


def main() -> None:
    records = read_manifest()
    dataset = build_dataset(records)
    print(f"FiftyOne dataset: {dataset.name} ({len(dataset)} samples)")
    print("Candidate labels are provisional; this app is for local review only.")
    session = fo.launch_app(dataset, address="127.0.0.1", port=PORT, auto=False)
    print(f"Open http://127.0.0.1:{PORT} in a browser to play the local videos.")
    session.wait()


if __name__ == "__main__":
    main()
