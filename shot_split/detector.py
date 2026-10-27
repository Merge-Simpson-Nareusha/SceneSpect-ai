"""
[File: detector.py]
Description: 비디오 프레임 추출, CLIP 임베딩 계산, 1차 변화 후보 탐지, 근접 후보 병합, 2차 정밀 탐색을 수행하는 핵심 로직 파일입니다.
"""

import cv2
import torch
import numpy as np
from PIL import Image

from .utils import get_histogram
from .config import (
    INTERVAL,
    CLIP_SIMILARITY_THRESHOLD,
    HISTOGRAM_DISTANCE_THRESHOLD,
    HISTOGRAM_MIN_DISTANCE,
    MERGE_WINDOW,
    REFINE_WINDOW,
    REFINE_HISTOGRAM_WEIGHT,
    REFINE_PIXEL_WEIGHT,
    BATCH_SIZE
)


def extract_frames(video_path):
    cap = cv2.VideoCapture(str(video_path))

    if not cap.isOpened():
        raise RuntimeError(f"영상을 열 수 없습니다: {video_path}")

    fps = cap.get(cv2.CAP_PROP_FPS)
    frame_count = cap.get(cv2.CAP_PROP_FRAME_COUNT)

    if fps <= 0 or frame_count <= 0:
        cap.release()
        raise RuntimeError("영상 FPS 또는 프레임 수를 확인할 수 없습니다.")

    duration = frame_count / fps

    frames = []
    histograms = []
    timestamps = []

    next_sample_time = 0.0
    frame_index = 0

    print(f"영상 길이: {duration:.2f}초")
    print(f"FPS: {fps:.2f}")
    print(f"1차 분석 간격: {INTERVAL}초")

    try:
        while True:
            success, frame = cap.read()

            if not success:
                break

            timestamp = frame_index / fps
            frame_index += 1

            if timestamp + 1e-6 < next_sample_time:
                continue

            histogram = get_histogram(frame)

            resized = cv2.resize(
                frame,
                (224, 224),
                interpolation=cv2.INTER_AREA
            )

            rgb = cv2.cvtColor(
                resized,
                cv2.COLOR_BGR2RGB
            )

            frames.append(Image.fromarray(rgb))
            histograms.append(histogram)
            timestamps.append(round(timestamp, 4))

            next_sample_time += INTERVAL

            if len(timestamps) % 250 == 0:
                print(
                    f"프레임 추출: {timestamp:.1f}"
                    f" / {duration:.1f}초"
                )

    finally:
        cap.release()

    print(f"추출 프레임: {len(frames)}개")

    return frames, histograms, timestamps, duration, fps


def extract_embeddings(frames, model, processor, device):
    embeddings = []

    model.eval()

    print("CLIP 임베딩 계산 시작...")

    with torch.inference_mode():
        for start in range(0, len(frames), BATCH_SIZE):
            batch = frames[start:start + BATCH_SIZE]

            inputs = processor(
                images=batch,
                return_tensors="pt"
            )

            pixel_values = inputs["pixel_values"].to(device)

            features = model.get_image_features(
                pixel_values=pixel_values
            )

            if hasattr(features, "image_embeds"):
                features = features.image_embeds
            elif hasattr(features, "pooler_output"):
                features = features.pooler_output
            elif isinstance(features, tuple):
                features = features[0]

            features = torch.nn.functional.normalize(
                features.float(),
                p=2,
                dim=-1
            )

            embeddings.append(features.cpu())

            completed = min(
                start + BATCH_SIZE,
                len(frames)
            )

            print(
                f"\rCLIP 진행: {completed}/{len(frames)}",
                end="",
                flush=True
            )

    print()

    if not embeddings:
        raise RuntimeError("CLIP 임베딩을 계산하지 못했습니다.")

    return torch.cat(embeddings, dim=0)


def detect_changes(embeddings, histograms, timestamps):
    candidates = []

    for i in range(1, len(timestamps)):
        similarity = torch.sum(
            embeddings[i - 1] * embeddings[i]
        ).item()

        histogram_distance = float(
            cv2.compareHist(
                histograms[i - 1],
                histograms[i],
                cv2.HISTCMP_BHATTACHARYYA
            )
        )

        clip_changed = (
            similarity < CLIP_SIMILARITY_THRESHOLD
        )

        histogram_changed = (
            histogram_distance > HISTOGRAM_DISTANCE_THRESHOLD
        )

        combined_change = (
            clip_changed
            and histogram_distance > HISTOGRAM_MIN_DISTANCE
        )

        if not (combined_change or histogram_changed):
            continue

        clip_change = max(0.0, 1.0 - similarity)

        score = (
            0.6 * clip_change
            + 0.4 * histogram_distance
        )

        candidates.append({
            "timestamp": timestamps[i],
            "previous_timestamp": timestamps[i - 1],
            "cosine_similarity": round(similarity, 4),
            "histogram_distance": round(
                histogram_distance, 4
            ),
            "change_score": round(float(score), 4)
        })

    print(f"1차 검출 후보: {len(candidates)}개")

    return candidates


def merge_nearby_candidates(candidates):
    if not candidates:
        return []

    candidates = sorted(
        candidates,
        key=lambda item: item["timestamp"]
    )

    merged = []
    group = [candidates[0]]

    for candidate in candidates[1:]:
        gap = (
            candidate["timestamp"]
            - group[-1]["timestamp"]
        )

        if gap <= MERGE_WINDOW:
            group.append(candidate)
        else:
            best = max(
                group,
                key=lambda item: item["change_score"]
            )

            best = dict(best)
            best["merged_candidate_count"] = len(group)
            merged.append(best)

            group = [candidate]

    best = max(
        group,
        key=lambda item: item["change_score"]
    )

    best = dict(best)
    best["merged_candidate_count"] = len(group)
    merged.append(best)

    print(f"병합 후 후보: {len(merged)}개")

    return merged


def refine_candidate(cap, candidate, fps, duration):
    center = candidate["timestamp"]

    start_time = max(
        0.0,
        center - REFINE_WINDOW
    )

    end_time = min(
        duration,
        center + REFINE_WINDOW
    )

    start_frame = max(
        0,
        int(round(start_time * fps))
    )

    end_frame = int(round(end_time * fps))

    cap.set(
        cv2.CAP_PROP_POS_FRAMES,
        start_frame
    )

    previous_frame = None
    previous_histogram = None

    best_time = center
    best_score = -1.0
    checked_frames = 0

    for frame_index in range(start_frame, end_frame + 1):
        success, frame = cap.read()

        if not success:
            break

        timestamp = frame_index / fps

        if previous_frame is not None:
            histogram = get_histogram(frame)

            histogram_distance = float(
                cv2.compareHist(
                    previous_histogram,
                    histogram,
                    cv2.HISTCMP_BHATTACHARYYA
                )
            )

            gray_current = cv2.cvtColor(
                frame,
                cv2.COLOR_BGR2GRAY
            )

            pixel_difference = float(
                cv2.absdiff(
                    previous_frame,
                    gray_current
                ).mean() / 255.0
            )

            score = (
                REFINE_HISTOGRAM_WEIGHT * histogram_distance
                + REFINE_PIXEL_WEIGHT * pixel_difference
            )

            if score > best_score:
                best_score = score
                best_time = timestamp

            checked_frames += 1

            previous_frame = gray_current
            previous_histogram = histogram

        else:
            previous_frame = cv2.cvtColor(
                frame,
                cv2.COLOR_BGR2GRAY
            )

            previous_histogram = get_histogram(frame)

    result = dict(candidate)

    result["coarse_timestamp"] = round(center, 4)
    result["timestamp"] = round(best_time, 4)
    result["refinement_score"] = round(
        max(best_score, 0.0), 4
    )
    result["refinement_frames_checked"] = checked_frames
    result["review_required"] = True

    return result


def refine_candidates(candidates, video_path, fps, duration):
    if not candidates:
        return []

    cap = cv2.VideoCapture(str(video_path))

    if not cap.isOpened():
        raise RuntimeError("정밀 탐색용 영상을 열 수 없습니다.")

    refined = []

    try:
        print("2차 정밀 탐색 시작...")

        for index, candidate in enumerate(candidates, start=1):
            result = refine_candidate(
                cap,
                candidate,
                fps,
                duration
            )

            refined.append(result)

            print(
                f"\r정밀 탐색: {index}/{len(candidates)}"
                f" | {result['coarse_timestamp']:.3f}s"
                f" -> {result['timestamp']:.3f}s",
                end="",
                flush=True
            )

    finally:
        cap.release()

    print()

    refined = merge_nearby_candidates(refined)

    return refined