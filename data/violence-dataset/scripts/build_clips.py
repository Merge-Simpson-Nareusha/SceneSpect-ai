#!/usr/bin/env python3
"""Extract human-approved clips without downloading or inventing labels."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


LABEL_NAMES = {0: "non_violent", 1: "violent"}
# CONTRACT: 이 데이터셋의 split 이름은 val이며(RWF manifest의 validation과 다름) 같은 원본은 한 split에만 둔다.
SPLITS = {"train", "val", "test", "limit_case"}


def load_jsonl(path: Path) -> list[dict]:
    rows: list[dict] = []
    if not path.exists():
        raise FileNotFoundError(path)
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            value = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"{path}:{line_number}: invalid JSON: {exc}") from exc
        if not isinstance(value, dict):
            raise ValueError(f"{path}:{line_number}: each row must be an object")
        rows.append(value)
    return rows


def load_sources(path: Path) -> dict[str, dict]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    sources = payload.get("sources", [])
    by_id = {row["source_video_id"]: row for row in sources}
    if len(by_id) != len(sources):
        raise ValueError("sources.json contains duplicate source_video_id values")
    return by_id


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def resolve_source_path(value: str) -> Path:
    path = Path(value).expanduser()
    if path.is_absolute():
        return path
    candidates = [Path.cwd() / path, Path(__file__).resolve().parents[3] / path]
    for candidate in candidates:
        if candidate.is_file():
            return candidate.resolve()
    return candidates[0].resolve()


def validate_segments(sources: dict[str, dict], segments: list[dict]) -> list[str]:
    errors: list[str] = []
    seen_ids: set[str] = set()
    source_splits: dict[str, str] = {}
    for index, segment in enumerate(segments, 1):
        prefix = f"segment {index}"
        source_id = segment.get("source_video_id")
        segment_id = segment.get("segment_id")
        source = sources.get(source_id)
        if not source:
            errors.append(f"{prefix}: unknown source_video_id={source_id!r}")
            continue
        if source.get("permission_status") != "confirmed":
            errors.append(f"{prefix}: source {source_id} permission_status is not confirmed")
        if source.get("downloaded") is not True or not source.get("input_video_path"):
            errors.append(f"{prefix}: source {source_id} has no authorized local input_video_path")
        if segment_id in seen_ids:
            errors.append(f"{prefix}: duplicate segment_id={segment_id!r}")
        seen_ids.add(segment_id)
        try:
            start = float(segment["start_sec"])
            end = float(segment["end_sec"])
        except (KeyError, TypeError, ValueError):
            errors.append(f"{prefix}: start_sec/end_sec must be numeric")
            continue
        if start < 0 or end <= start:
            errors.append(f"{prefix}: require 0 <= start_sec < end_sec")
        duration = source.get("duration_seconds")
        if duration is not None and end > float(duration) + 0.25:
            errors.append(f"{prefix}: end_sec exceeds recorded source duration")
        label = segment.get("label")
        if label not in (0, 1):
            errors.append(f"{prefix}: label must be 0 or 1; pending/abstained rows cannot be extracted")
        if segment.get("split") not in SPLITS:
            errors.append(f"{prefix}: split must be one of {sorted(SPLITS)}")
        if segment.get("review_status") != "approved":
            errors.append(f"{prefix}: review_status must be approved by a person")
        if source_id in source_splits and source_splits[source_id] != segment.get("split"):
            errors.append(f"{prefix}: source {source_id} is assigned to multiple splits")
        source_splits[source_id] = segment.get("split")
    return errors


def extract_clip(input_path: Path, output_path: Path, start: float, end: float) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = output_path.with_suffix(output_path.suffix + ".part")
    if output_path.exists() or temp_path.exists():
        raise FileExistsError(f"refusing to overwrite existing output: {output_path}")
    duration = end - start
    command = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-ss",
        f"{start:.6f}",
        "-i",
        str(input_path),
        "-t",
        f"{duration:.6f}",
        "-map",
        "0:v:0",
        "-map",
        "0:a?",
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-crf",
        "18",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-movflags",
        "+faststart",
        "-f",
        "mp4",
        "-n",
        str(temp_path),
    ]
    try:
        subprocess.run(command, check=True)
        temp_path.replace(output_path)
    except Exception:
        temp_path.unlink(missing_ok=True)
        raise


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sources", type=Path, default=Path("sources/sources.json"))
    parser.add_argument("--segments", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, default=Path("."))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    try:
        sources = load_sources(args.sources)
        segments = load_jsonl(args.segments)
        errors = validate_segments(sources, segments)
        if errors:
            print("Refusing to extract clips:", file=sys.stderr)
            for error in errors:
                print(f"- {error}", file=sys.stderr)
            return 2
        if not segments:
            print("No approved segments supplied; no clips were created.", file=sys.stderr)
            return 2

        output_dir = args.output_dir.resolve()
        metadata_dir = output_dir / "metadata"
        metadata_dir.mkdir(parents=True, exist_ok=True)
        metadata_path = metadata_dir / "clip_metadata.jsonl"
        records: list[dict] = []
        for segment in segments:
            source = sources[segment["source_video_id"]]
            input_path = resolve_source_path(source["input_video_path"])
            if not input_path.is_file():
                raise FileNotFoundError(f"authorized source file not found: {input_path}")
            clip_id = f"{segment['source_video_id']}__{segment['segment_id']}"
            output_path = output_dir / "clips" / LABEL_NAMES[segment["label"]] / f"{clip_id}.mp4"
            if not args.dry_run:
                extract_clip(input_path, output_path, float(segment["start_sec"]), float(segment["end_sec"]))
                file_path = output_path.relative_to(output_dir).as_posix()
                file_sha256 = sha256(output_path)
            else:
                file_path = output_path.relative_to(output_dir).as_posix()
                file_sha256 = None
            records.append(
                {
                    "source_video_id": segment["source_video_id"],
                    "clip_id": clip_id,
                    "start_sec": float(segment["start_sec"]),
                    "end_sec": float(segment["end_sec"]),
                    "label": int(segment["label"]),
                    "split": segment["split"],
                    "file_path": file_path,
                    "source_group": source["source_group"],
                    "sha256": file_sha256,
                    "review_status": segment["review_status"],
                    "created_at": datetime.now(timezone.utc).isoformat(),
                }
            )
        if not args.dry_run:
            metadata_path.write_text(
                "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in records),
                encoding="utf-8",
            )
        print(json.dumps({"clips": len(records), "dry_run": args.dry_run}, ensure_ascii=False))
        return 0
    except (FileNotFoundError, OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
