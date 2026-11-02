"""Launch FiftyOne for the real local candidate video clips."""

from __future__ import annotations

import json
import hashlib
from pathlib import Path

import fiftyone as fo
from fiftyone import ViewField as F


DATASET_ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = DATASET_ROOT / "manifests" / "manifest.jsonl"
DATASET_NAME = "violence_candidate_clips"
PORT = 5151
MANIFEST_SHA256 = hashlib.sha256(MANIFEST_PATH.read_bytes()).hexdigest()
GROUND_TRUTH_CLASSES = ["violent", "non_violent", "uncertain", "excluded", "unreviewed"]
QUALITY_FLAGS = ["low_resolution", "occluded", "mixed_action", "bad_boundary"]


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
            configure_review_fields(dataset)
            return dataset
        raise RuntimeError(
            "Manifest changed; refusing to delete a persistent dataset that may contain human labels. "
            "Export or rename the existing FiftyOne dataset first."
        )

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
    configure_review_fields(dataset)
    return dataset


def configure_review_fields(dataset: fo.Dataset) -> None:
    schema = dataset.get_field_schema()
    if "ground_truth" not in schema:
        dataset.add_sample_field(
            "ground_truth",
            fo.EmbeddedDocumentField,
            embedded_doc_type=fo.Classification,
        )
    if "quality_flags" not in schema:
        dataset.add_sample_field("quality_flags", fo.ListField, subfield=fo.StringField)
    if "review_note" not in schema:
        dataset.add_sample_field("review_note", fo.StringField)
    if "reviewer" not in schema:
        dataset.add_sample_field("reviewer", fo.StringField)
    if "reviewed_at" not in schema:
        dataset.add_sample_field("reviewed_at", fo.DateTimeField)

    for sample in dataset:
        changed = False
        if sample.ground_truth is None:
            sample.ground_truth = fo.Classification(label="unreviewed")
            changed = True
        if sample.quality_flags is None:
            sample.quality_flags = []
            changed = True
        if sample.review_status == "ai_provisional":
            sample.review_status = "unreviewed"
            changed = True
        if changed:
            sample.save()

    dataset.set_label_schemas(
        {
            "ground_truth": {
                "type": "classification",
                "component": "radio",
                "classes": GROUND_TRUTH_CLASSES,
                "attributes": [],
            },
            "quality_flags": {
                "type": "list<str>",
                "component": "dropdown",
                "values": QUALITY_FLAGS,
            },
            "review_note": {"type": "str", "component": "text"},
        }
    )
    dataset.activate_label_schemas()

    views = {
        "01_short_priority": dataset.match(F("source_video_id") == "0mJV2BFUrvc"),
        "02_unreviewed": dataset.match(F("ground_truth.label") == "unreviewed"),
        "03_uncertain_or_excluded": dataset.match(
            F("ground_truth.label").is_in(["uncertain", "excluded"])
        ),
    }
    for name, view in views.items():
        if dataset.has_saved_view(name):
            dataset.delete_saved_view(name)
        dataset.save_view(name, view)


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
