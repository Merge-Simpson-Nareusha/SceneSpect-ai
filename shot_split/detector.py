"""
[File: detector.py]
Description: 비디오 프레임 추출, CLIP 임베딩 계산, 1차 변화 후보 탐지, 근접 후보 병합, 2차 정밀 탐색을 수행하는 핵심 로직 파일입니다.
"""

import cv2
import torch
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


def detect_video_changes(video_path, model, processor, device):
    cap = cv2.VideoCapture(str(video_path))

    if not cap.isOpened():
        raise RuntimeError(f"영상을 열 수 없습니다: {video_path}")

    fps = cap.get(cv2.CAP_PROP_FPS)
    frame_count = cap.get(cv2.CAP_PROP_FRAME_COUNT)

    if fps <= 0 or frame_count <= 0:
        cap.release()
        raise RuntimeError("영상 FPS 또는 프레임 수를 확인할 수 없습니다.")

    duration = frame_count / fps

    batch = []
    batch_histograms = []
    batch_timestamps = []
    candidates = []
    previous = None
    model.eval()

    next_sample_time = 0.0
    frame_index = 0
    sample_count = 0

    def flush_batch():
        nonlocal previous
        features = _embed_batch(batch, model, processor, device)
        for embedding, histogram, sampled_at in zip(
            features, batch_histograms, batch_timestamps
        ):
            current = (embedding, histogram, sampled_at)
            if previous is not None:
                candidate = _candidate_from_pair(previous, current)
                if candidate is not None:
                    candidates.append(candidate)
            previous = current
        batch.clear()
        batch_histograms.clear()
        batch_timestamps.clear()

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

            batch_histograms.append(get_histogram(frame))

            resized = cv2.resize(
                frame,
                (224, 224),
                interpolation=cv2.INTER_AREA
            )

            rgb = cv2.cvtColor(
                resized,
                cv2.COLOR_BGR2RGB
            )

            batch.append(Image.fromarray(rgb))
            batch_timestamps.append(round(timestamp, 4))
            sample_count += 1

            if len(batch) == BATCH_SIZE:
                flush_batch()

            next_sample_time += INTERVAL

            if sample_count % 250 == 0:
                print(
                    f"\r프레임 추출 및 CLIP 처리: {timestamp:.1f}"
                    f" / {duration:.1f}초",
                    end="",
                    flush=True,
                )

    finally:
        cap.release()

    if batch:
        flush_batch()

    print(f"추출 프레임: {sample_count}개")
    if sample_count < 2:
        raise RuntimeError("비교할 프레임이 부족합니다.")
    print(f"1차 검출 후보: {len(candidates)}개")
    return candidates, duration, fps


def _embed_batch(images, model, processor, device):
    inputs = processor(images=images, return_tensors="pt")
    with torch.inference_mode():
        features = model.get_image_features(
            pixel_values=inputs["pixel_values"].to(device)
        )
        if hasattr(features, "image_embeds"):
            features = features.image_embeds
        elif hasattr(features, "pooler_output"):
            features = features.pooler_output
        elif isinstance(features, tuple):
            features = features[0]
        return torch.nn.functional.normalize(features.float(), p=2, dim=-1).cpu()


def _candidate_from_pair(previous, current):
    previous_embedding, previous_histogram, previous_timestamp = previous
    embedding, histogram, timestamp = current
    similarity = torch.sum(previous_embedding * embedding).item()
    histogram_distance = float(cv2.compareHist(
        previous_histogram, histogram, cv2.HISTCMP_BHATTACHARYYA
    ))
    clip_changed = similarity < CLIP_SIMILARITY_THRESHOLD
    histogram_changed = histogram_distance > HISTOGRAM_DISTANCE_THRESHOLD
    combined_change = clip_changed and histogram_distance > HISTOGRAM_MIN_DISTANCE
    if not (combined_change or histogram_changed):
        return None
    clip_change = max(0.0, 1.0 - similarity)
    score = 0.6 * clip_change + 0.4 * histogram_distance
    return {
        "timestamp": timestamp,
        "previous_timestamp": previous_timestamp,
        "cosine_similarity": round(similarity, 4),
        "histogram_distance": round(histogram_distance, 4),
        "change_score": round(float(score), 4),
    }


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
