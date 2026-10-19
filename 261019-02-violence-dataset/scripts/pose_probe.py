#!/usr/bin/env python3
"""Optional COCO-pose smoke probe; never creates action labels."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--video", type=Path, required=True)
    parser.add_argument("--model", type=Path, required=True, help="Existing local COCO pose checkpoint; no download is performed")
    parser.add_argument("--every-nth-frame", type=int, default=15)
    parser.add_argument("--output", type=Path, default=Path("records/pose_probe.json"))
    args = parser.parse_args()

    if not args.video.is_file():
        raise SystemExit(f"video not found: {args.video}")
    if not args.model.is_file():
        raise SystemExit(f"pose model not found locally; refusing to download: {args.model}")
    if args.every_nth_frame < 1:
        raise SystemExit("--every-nth-frame must be >= 1")

    import cv2
    from ultralytics import YOLO

    capture = cv2.VideoCapture(str(args.video))
    if not capture.isOpened():
        raise SystemExit(f"could not open video: {args.video}")
    model = YOLO(str(args.model))
    sampled_frames = 0
    frames_with_people = 0
    detected_people = 0
    visible_keypoints = 0
    frame_index = 0
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        if frame_index % args.every_nth_frame == 0:
            sampled_frames += 1
            result = model.predict(frame, verbose=False)[0]
            count = len(result.boxes) if result.boxes is not None else 0
            detected_people += count
            if count:
                frames_with_people += 1
            if result.keypoints is not None and result.keypoints.xy is not None:
                visible_keypoints += int(result.keypoints.xy.shape[0])
        frame_index += 1
    capture.release()
    summary = {
        "video": str(args.video),
        "model": str(args.model),
        "sampled_frames": sampled_frames,
        "frames_with_people": frames_with_people,
        "detected_people_total": detected_people,
        "person_instances_with_keypoints": visible_keypoints,
        "warning": "Pose output is auxiliary evidence only and must not generate violence labels.",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
