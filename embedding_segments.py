
import argparse
import cv2
import json
import time
import torch
import numpy as np

from pathlib import Path
from PIL import Image
from transformers import CLIPModel, CLIPProcessor


# ==========================================
# 1. 설정
# ==========================================

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_VIDEO_PATH = BASE_DIR / "output" / "videos" / "video.f699.mp4"
DEFAULT_OUTPUT_PATH = BASE_DIR / "output" / "scenes" / "embedding_change_candidates.json"

# 1차 탐색: 0.2초 간격
INTERVAL = 0.2

# CLIP 유사도 임계값
CLIP_SIMILARITY_THRESHOLD = 0.88

# 색상 히스토그램 변화 임계값
HISTOGRAM_DISTANCE_THRESHOLD = 0.62

# CLIP 변화와 히스토그램 변화가 함께 있을 때의 최소 조건
HISTOGRAM_MIN_DISTANCE = 0.15

# 가까운 후보 병합 간격
MERGE_WINDOW = 0.35

# 2차 탐색 범위: 후보 앞뒤 0.25초
REFINE_WINDOW = 0.25

# 2차 탐색 결과를 기록할 때 사용할 프레임 점수
# 실제 확률이나 정확도가 아니라 변화량 점수입니다.
REFINE_HISTOGRAM_WEIGHT = 0.6
REFINE_PIXEL_WEIGHT = 0.4

MODEL_NAME = "openai/clip-vit-base-patch32"
BATCH_SIZE = 16

# 정답 전환 시점이 있으면 초 단위로 입력하세요.
# 예: [6.067, 10.067, 14.067]
# 비워 두면 성능 지표는 계산하지 않습니다.
GROUND_TRUTH_TIMESTAMPS = []

# 정답과 검출 시점이 이 범위 이내이면 일치로 판단
MATCH_TOLERANCE = 0.5


# ==========================================
# 2. 실행 장치
# ==========================================

def get_device():
    if torch.cuda.is_available():
        return torch.device("cuda")

    if (
        hasattr(torch.backends, "mps")
        and torch.backends.mps.is_available()
    ):
        return torch.device("mps")

    return torch.device("cpu")


# ==========================================
# 3. 히스토그램
# ==========================================

def get_histogram(frame):
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)

    histogram = cv2.calcHist(
        [hsv],
        [0, 1],
        None,
        [32, 32],
        [0, 180, 0, 256]
    )

    cv2.normalize(
        histogram,
        histogram,
        alpha=1,
        norm_type=cv2.NORM_L1
    )

    return histogram


# ==========================================
# 4. 1차 프레임 추출
# ==========================================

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


# ==========================================
# 5. CLIP 임베딩
# ==========================================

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

            # Transformers 버전별 반환 형태 대응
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


# ==========================================
# 6. 1차 변화 후보 탐지
# ==========================================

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


# ==========================================
# 7. 가까운 후보 병합
# ==========================================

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


# ==========================================
# 8. 2차 정밀 탐색
# ==========================================

def refine_candidate(cap, candidate, fps, duration):
    """
    1차 검출 시점 주변의 모든 프레임을 확인합니다.

    히스토그램 변화와 픽셀 변화가 가장 큰 시점을
    정밀 후보로 기록합니다.

    주의: 가장 큰 변화가 반드시 실제 장면 전환인 것은 아닙니다.
    """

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

    # 정밀 탐색 후 가까워진 후보도 다시 병합
    refined = merge_nearby_candidates(refined)

    return refined


# ==========================================
# 9. 정답 시점이 있을 때 성능 평가
# ==========================================

def evaluate_results(predicted, ground_truth, tolerance):
    if not ground_truth:
        return {
            "evaluated": False,
            "reason": "정답 전환 시점이 입력되지 않았습니다."
        }

    predictions = sorted(float(x) for x in predicted)
    truths = sorted(float(x) for x in ground_truth)

    matched_prediction_indices = set()
    matched_truth_indices = set()
    errors = []

    # 가장 가까운 예측과 정답을 1:1로 매칭
    pairs = []

    for pi, prediction in enumerate(predictions):
        for ti, truth in enumerate(truths):
            error = abs(prediction - truth)

            if error <= tolerance:
                pairs.append((error, pi, ti))

    pairs.sort()

    for error, pi, ti in pairs:
        if (
            pi in matched_prediction_indices
            or ti in matched_truth_indices
        ):
            continue

        matched_prediction_indices.add(pi)
        matched_truth_indices.add(ti)
        errors.append(error)

    true_positive = len(errors)
    false_positive = len(predictions) - true_positive
    false_negative = len(truths) - true_positive

    precision = (
        true_positive / len(predictions)
        if predictions else 0.0
    )

    recall = (
        true_positive / len(truths)
        if truths else 0.0
    )

    f1 = (
        2 * precision * recall / (precision + recall)
        if precision + recall else 0.0
    )

    return {
        "evaluated": True,
        "match_tolerance_seconds": tolerance,
        "ground_truth_count": len(truths),
        "prediction_count": len(predictions),
        "true_positive": true_positive,
        "false_positive": false_positive,
        "false_negative": false_negative,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1_score": round(f1, 4),
        "mean_absolute_error_seconds": (
            round(float(np.mean(errors)), 4)
            if errors else None
        ),
        "matched_errors_seconds": [
            round(float(error), 4)
            for error in errors
        ]
    }


# ==========================================
# 10. 메인 실행
# ==========================================

def main():
    parser = argparse.ArgumentParser(
        description="영상 파일의 장면 전환 후보 시점을 탐지합니다."
    )
    parser.add_argument(
        "video",
        nargs="?",
        help="분석할 영상 파일 경로 (예: /Users/name/Desktop/video.mp4)",
    )
    parser.add_argument(
        "--output",
        help="결과 JSON 저장 경로 (선택 사항)",
    )
    args = parser.parse_args()

    # 영상 경로를 지정하면 해당 파일을 분석하고,
    # 지정하지 않으면 기존 기본 영상 경로를 사용합니다.
    video_path = (
        Path(args.video).expanduser().resolve()
        if args.video
        else DEFAULT_VIDEO_PATH
    )

    # 서로 다른 영상을 분석해도 결과가 덮어써지지 않도록
    # 입력 영상 이름을 결과 파일 이름에 사용합니다.
    if args.output:
        output_path = Path(args.output).expanduser().resolve()
    elif args.video:
        output_path = (
            BASE_DIR / "output" / "scenes"
            / f"{video_path.stem}_embedding_change_candidates.json"
        )
    else:
        output_path = DEFAULT_OUTPUT_PATH

    start_time = time.perf_counter()

    if not video_path.is_file():
        raise FileNotFoundError(
            f"영상 파일을 찾을 수 없습니다: {video_path}"
        )

    device = get_device()

    print(f"영상: {video_path}")
    print(f"장치: {device}")

    print("CLIP 모델 로딩...")

    processor = CLIPProcessor.from_pretrained(
        MODEL_NAME
    )

    model = CLIPModel.from_pretrained(
        MODEL_NAME
    ).to(device)

    frames, histograms, timestamps, duration, fps = (
        extract_frames(video_path)
    )

    if len(frames) < 2:
        raise RuntimeError("비교할 프레임이 부족합니다.")

    embeddings = extract_embeddings(
        frames,
        model,
        processor,
        device
    )

    # 대용량 메모리 점유를 줄이기 위해 사용 후 해제
    del frames

    raw_candidates = detect_changes(
        embeddings,
        histograms,
        timestamps
    )

    coarse_candidates = merge_nearby_candidates(
        raw_candidates
    )

    # 2차 정밀 탐색
    final_candidates = refine_candidates(
        coarse_candidates,
        video_path,
        fps,
        duration
    )

    # 선택적으로 정답 데이터와 비교
    evaluation = evaluate_results(
        [item["timestamp"] for item in final_candidates],
        GROUND_TRUTH_TIMESTAMPS,
        MATCH_TOLERANCE
    )

    elapsed = time.perf_counter() - start_time

    result = {
        "video": str(video_path),
        "duration_seconds": round(duration, 3),
        "fps": round(fps, 3),
        "method": "CLIP + HSV Histogram + Frame Refinement",
        "device": str(device),
        "settings": {
            "sampling_interval": INTERVAL,
            "clip_similarity_threshold":
                CLIP_SIMILARITY_THRESHOLD,
            "histogram_distance_threshold":
                HISTOGRAM_DISTANCE_THRESHOLD,
            "merge_window": MERGE_WINDOW,
            "refine_window": REFINE_WINDOW,
            "match_tolerance": MATCH_TOLERANCE
        },
        "extracted_frame_count": len(timestamps),
        "raw_candidate_count": len(raw_candidates),
        "coarse_candidate_count": len(coarse_candidates),
        "final_candidate_count": len(final_candidates),
        "runtime_seconds": round(elapsed, 3),
        "evaluation": evaluation,
        "candidates": final_candidates
    }

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with open(
        output_path,
        "w",
        encoding="utf-8"
    ) as file:
        json.dump(
            result,
            file,
            ensure_ascii=False,
            indent=2
        )

    print("\n========== 분석 완료 ==========")
    print(f"영상 길이: {duration:.2f}초")
    print(f"추출 프레임: {len(timestamps)}개")
    print(f"1차 후보: {len(raw_candidates)}개")
    print(f"병합 후 후보: {len(coarse_candidates)}개")
    print(f"최종 후보: {len(final_candidates)}개")
    print(f"전체 처리 시간: {elapsed:.2f}초")
    print(f"저장 위치: {output_path.resolve()}")

    if evaluation["evaluated"]:
        print("\n========== 평가 결과 ==========")
        print(f"Precision: {evaluation['precision']}")
        print(f"Recall: {evaluation['recall']}")
        print(f"F1-score: {evaluation['f1_score']}")
        print(
            "평균 시점 오차: "
            f"{evaluation['mean_absolute_error_seconds']}초"
        )
    else:
        print("\n정답 시점이 없어 성능 지표는 계산하지 않았습니다.")

    print("\n최종 전환 후보:")

    for candidate in final_candidates[:20]:
        print(
            f"{candidate['timestamp']:.3f}s"
            f" (기존 후보: "
            f"{candidate['coarse_timestamp']:.3f}s)"
            f" | 변화 점수: "
            f"{candidate['refinement_score']:.4f}"
        )


if __name__ == "__main__":
    main()
