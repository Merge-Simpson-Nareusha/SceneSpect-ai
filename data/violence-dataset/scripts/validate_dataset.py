#!/usr/bin/env python3
"""Validate clips and create the required group-safe manifest."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path


def load_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    rows = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        value = json.loads(line)
        if not isinstance(value, dict):
            raise ValueError(f"{path}:{line_number}: row must be an object")
        rows.append(value)
    return rows


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def probe(path: Path) -> dict:
    command = [
        "ffprobe",
        "-v",
        "error",
        "-print_format",
        "json",
        "-show_entries",
        "format=duration:stream=index,codec_type,width,height,r_frame_rate,nb_frames",
        str(path),
    ]
    result = subprocess.run(command, check=True, capture_output=True, text=True)
    payload = json.loads(result.stdout)
    video = next((s for s in payload.get("streams", []) if s.get("codec_type") == "video"), None)
    if not video:
        raise ValueError(f"no video stream found: {path}")
    rate = video.get("r_frame_rate")
    fps = float(Fraction(rate)) if rate and rate != "0/0" else None
    return {
        "duration_sec": float(payload.get("format", {}).get("duration", 0.0)),
        "width": video.get("width"),
        "height": video.get("height"),
        "fps": fps,
        "frames": int(video["nb_frames"]) if video.get("nb_frames", "N/A") not in (None, "N/A") else None,
    }


def decode_ok(path: Path) -> bool:
    command = ["ffmpeg", "-v", "error", "-i", str(path), "-f", "null", "-"]
    return subprocess.run(command, capture_output=True, text=True).returncode == 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sources", type=Path, default=Path("sources/sources.json"))
    parser.add_argument("--clip-metadata", type=Path, default=Path("metadata/clip_metadata.jsonl"))
    parser.add_argument("--dataset-root", type=Path, default=Path("."))
    parser.add_argument("--manifest", type=Path, default=Path("manifests/manifest.jsonl"))
    parser.add_argument("--summary", type=Path, default=Path("records/validation-summary.json"))
    args = parser.parse_args()

    try:
        source_payload = json.loads(args.sources.read_text(encoding="utf-8"))
        sources = {row["source_video_id"]: row for row in source_payload.get("sources", [])}
        rows = load_jsonl(args.clip_metadata)
        errors: list[str] = []
        records: list[dict] = []
        source_splits: dict[str, set[str]] = defaultdict(set)
        hashes: dict[str, str] = {}
        label_counts: Counter[str] = Counter()

        for row in rows:
            clip_id = row.get("clip_id")
            source_id = row.get("source_video_id")
            path = args.dataset_root / row.get("file_path", "")
            if not clip_id or source_id not in sources:
                errors.append(f"invalid metadata row for clip_id={clip_id!r}")
                continue
            source = sources[source_id]
            if source.get("permission_status") != "confirmed":
                errors.append(f"{clip_id}: source permission is not confirmed")
            if row.get("review_status") != "approved":
                errors.append(f"{clip_id}: clip review_status is not approved")
            if row.get("label") not in (0, 1):
                errors.append(f"{clip_id}: label must be 0 or 1")
            if row.get("split") not in {"train", "val", "test", "limit_case"}:
                errors.append(f"{clip_id}: invalid split")
            source_splits[source.get("source_group", source_id)].add(row.get("split"))
            if not path.is_file():
                errors.append(f"{clip_id}: missing file {path}")
                continue
            try:
                media = probe(path)
            except (OSError, ValueError, subprocess.CalledProcessError, json.JSONDecodeError) as exc:
                errors.append(f"{clip_id}: ffprobe failed: {exc}")
                continue
            if not decode_ok(path):
                errors.append(f"{clip_id}: ffmpeg decode check failed")
            file_hash = sha256(path)
            if file_hash in hashes:
                errors.append(f"{clip_id}: duplicate file hash with {hashes[file_hash]}")
            hashes[file_hash] = clip_id
            label_counts[str(row["label"])] += 1
            records.append(
                {
                    "source_video_id": source_id,
                    "clip_id": clip_id,
                    "start_sec": float(row["start_sec"]),
                    "end_sec": float(row["end_sec"]),
                    "label": int(row["label"]),
                    "split": row["split"],
                    "file_path": path.relative_to(args.dataset_root).as_posix(),
                    "source_group": source.get("source_group", source_id),
                    "review_status": row.get("review_status"),
                    "sha256": file_hash,
                    "duration_sec": media["duration_sec"],
                    "width": media["width"],
                    "height": media["height"],
                    "fps": media["fps"],
                    "frames": media["frames"],
                }
            )

        for group, splits in source_splits.items():
            # CONSTRAINT: source_group이 여러 split에 걸치면 누수이므로 실패 처리한다.
            if len(splits) > 1:
                errors.append(f"source group {group} crosses splits: {sorted(splits)}")
        if not rows:
            errors.append("no extracted clip metadata found")
        if not records:
            errors.append("no valid clips available for a dataset manifest")

        args.manifest.parent.mkdir(parents=True, exist_ok=True)
        args.manifest.write_text(
            "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in records),
            encoding="utf-8",
        )
        summary = {
            "valid_clip_count": len(records),
            "label_counts": dict(label_counts),
            "split_counts": dict(Counter(row["split"] for row in records)),
            "source_groups": len(source_splits),
            "errors": errors,
            "status": "passed" if not errors and records else "blocked_or_failed",
        }
        args.summary.parent.mkdir(parents=True, exist_ok=True)
        args.summary.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return 0 if summary["status"] == "passed" else 2
    except (OSError, ValueError, json.JSONDecodeError, subprocess.CalledProcessError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
