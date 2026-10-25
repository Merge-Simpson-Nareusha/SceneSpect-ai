import cv2
import json
import torch
import numpy as np

from pathlib import Path
from PIL import Image
from transformers import CLIPModel, CLIPProcessor


# =========================
# 설정
# =========================

VIDEO_PATH = Path("output/videos/video.f699.mp4")

OUTPUT_PATH = Path(
    "output/scenes/embedding_change_candidates.json"
)

# 0.2초마다 프레임 분석
INTERVAL = 0.2

# CLIP 유사도 임계값
# 값이 낮을수록 두 프레임이 더 크게 달라야 후보가 됩니다.
CLIP_SIMILARITY_THRESHOLD = 0.88

# 색상 히스토그램 변화 임계값
HISTOGRAM_DISTANCE_THRESHOLD = 0.62

# 가까운 후보를 하나로 합칠 때 사용하는 시간 간격
MERGE_WINDOW = 0.35

# CLIP 모델
MODEL_NAME = "openai/clip-vit-base-patch32"

# 한 번에 처리할 프레임 수
BATCH_SIZE = 16


# =========================
# 실행 장치 선택
# =========================

def get_device():
    if torch.cuda.is_available():
        return torch.device("cuda")

    if (
        hasattr(torch.backends, "mps")
        and torch.backends.mps.is_available()
    ):
        return torch.device("mps")

    return torch.device("cpu")


# =========================
# 색상 히스토그램 계산
# =========================

def get_histogram(frame):
    """
    HSV 색상 히스토그램을 계산합니다.
    화면의 색상 분포가 얼마나 달라졌는지 비교합니다.
    """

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


# =========================
# 프레임 추출
# =========================

def extract_frames(video_path):
    cap = cv2.VideoCapture(str(video_path))

    if not cap.isOpened():
        raise RuntimeError(
            f"영상을 열 수 없습니다: {video_path}"
        )

    fps = cap.get(cv2.CAP_PROP_FPS)
    frame_count = cap.get(cv2.CAP_PROP_FRAME_COUNT)

    if fps <= 0 or frame_count <= 0:
        cap.release()
        raise RuntimeError("영상의 FPS 또는 프레임 수를 읽을 수 없습니다.")

    duration = frame_count / fps

    frames = []
    histograms = []
    timestamps = []

    next_sample_time = 0.0
    frame_index = 0

    print(f"영상 길이: {duration:.2f}초")
    print(f"FPS: {fps:.2f}")
    print(f"분석 간격: {INTERVAL}초")
    print("프레임 추출 시작...")

    while True:
        success, frame = cap.read()

        if not success:
            break

        timestamp = frame_index / fps
        frame_index += 1

        if timestamp + 1e-6 < next_sample_time:
            continue

        # 색상 히스토그램은 원본 프레임에서 계산
        histogram = get_histogram(frame)

        # CLIP 입력용 프레임은 작게 저장해 메모리 사용량 절약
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
        timestamps.append(round(timestamp, 3))

        next_sample_time += INTERVAL

        if len(timestamps) % 250 == 0:
            print(
                f"추출 진행: {timestamp:.1f}초 "
                f"/ 전체 {duration:.1f}초"
            )

    cap.release()

    print(f"추출 프레임 수: {len(frames)}")

    return frames, histograms, timestamps, duration


# =========================
# CLIP 임베딩 계산
# =========================

def extract_embeddings(frames, model, processor, device):
    embeddings = []

    print("CLIP 임베딩 계산 시작...")

    model.eval()

    with torch.inference_mode():
        for start in range(0, len(frames), BATCH_SIZE):
            batch_frames = frames[
                start:start + BATCH_SIZE
            ]

            inputs = processor(
                images=batch_frames,
                return_tensors="pt"
            )

            pixel_values = inputs["pixel_values"].to(device)

            features = model.get_image_features(
                pixel_values=pixel_values
            )

            # Transformers 버전에 따라 반환 형태가 다를 수 있어 처리
            if hasattr(features, "pooler_output"):
                features = features.pooler_output
            elif hasattr(features, "image_embeds"):
                features = features.image_embeds
            elif isinstance(features, tuple):
                features = features[0]

            # 각 임베딩을 단위 벡터로 정규화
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

            if completed % 256 == 0 or completed == len(frames):
                print(
                    f"임베딩 진행: {completed}/{len(frames)}"
                )

    if not embeddings:
        return torch.empty((0, 0))

    return torch.cat(embeddings, dim=0)


# =========================
# 화면 변화 후보 탐지
# =========================

def detect_changes(
    embeddings,
    histograms,
    timestamps
):
    candidates = []

    for i in range(1, len(timestamps)):
        # CLIP 임베딩 간 코사인 유사도
        similarity = torch.sum(
            embeddings[i - 1] * embeddings[i]
        ).item()

        # 두 프레임의 색상 분포 차이: 0에 가까우면 비슷함
        histogram_distance = cv2.compareHist(
            histograms[i - 1],
            histograms[i],
            cv2.HISTCMP_BHATTACHARYYA
        )

        # CLIP과 색상 변화가 모두 유의미하거나,
        # 색상 분포가 매우 크게 달라진 경우 후보로 판단
        clip_changed = (
            similarity < CLIP_SIMILARITY_THRESHOLD
        )

        histogram_changed = (
            histogram_distance > HISTOGRAM_DISTANCE_THRESHOLD
        )

        if (
            clip_changed and histogram_distance > 0.15
        ) or histogram_changed:

            # 정렬 및 후보 우선순위용 변화 점수
            clip_change = max(0.0, 1.0 - similarity)

            change_score = (
                0.6 * clip_change
                + 0.4 * histogram_distance
            )

            candidates.append({
                "timestamp": timestamps[i],
                "previous_timestamp": timestamps[i - 1],
                "cosine_similarity": round(
                    similarity, 4
                ),
                "histogram_distance": round(
                    float(histogram_distance), 4
                ),
                "change_score": round(
                    float(change_score), 4
                ),
                "review_required": True
            })

    return candidates


# =========================
# 가까운 후보 병합
# =========================

def merge_nearby_candidates(candidates):
    if not candidates:
        return []

    candidates = sorted(
        candidates,
        key=lambda item: item["timestamp"]
    )

    merged = []
    current_group = [candidates[0]]

    for candidate in candidates[1:]:
        previous = current_group[-1]

        gap = (
            candidate["timestamp"]
            - previous["timestamp"]
        )

        if gap <= MERGE_WINDOW:
            current_group.append(candidate)
        else:
            # 한 그룹에서 변화 점수가 가장 높은 후보 선택
            best = max(
                current_group,
                key=lambda item: item["change_score"]
            )

            merged.append(best)
            current_group = [candidate]

    best = max(
        current_group,
        key=lambda item: item["change_score"]
    )

    merged.append(best)

    return merged


# =========================
# 메인
# =========================

def main():
    if not VIDEO_PATH.exists():
        raise FileNotFoundError(
            f"영상 파일을 찾을 수 없습니다: {VIDEO_PATH}"
        )

    device = get_device()

    print(f"영상: {VIDEO_PATH.resolve()}")
    print(f"장치: {device}")
    print("CLIP 모델을 불러오는 중...")

    processor = CLIPProcessor.from_pretrained(
        MODEL_NAME
    )

    model = CLIPModel.from_pretrained(
        MODEL_NAME
    ).to(device)

    frames, histograms, timestamps, duration = (
        extract_frames(VIDEO_PATH)
    )

    if len(frames) < 2:
        raise RuntimeError(
            "비교할 프레임이 부족합니다."
        )

    embeddings = extract_embeddings(
        frames,
        model,
        processor,
        device
    )

    print("화면 변화 후보 탐지 중...")

    raw_candidates = detect_changes(
        embeddings,
        histograms,
        timestamps
    )

    final_candidates = merge_nearby_candidates(
        raw_candidates
    )

    result = {
        "video": str(VIDEO_PATH),
        "duration": round(duration, 3),
        "sampling_interval": INTERVAL,
        "method": "CLIP + HSV Histogram",
        "extracted_frame_count": len(frames),
        "raw_candidate_count": len(raw_candidates),
        "merged_candidate_count": len(final_candidates),
        "candidates": final_candidates
    }

    OUTPUT_PATH.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with open(
        OUTPUT_PATH,
        "w",
        encoding="utf-8"
    ) as file:
        json.dump(
            result,
            file,
            ensure_ascii=False,
            indent=2
        )

    print("\n분석 완료")
    print(f"영상 길이: {duration:.2f}초")
    print(f"추출 프레임 수: {len(frames)}")
    print(f"병합 전 후보 수: {len(raw_candidates)}")
    print(f"병합 후 후보 수: {len(final_candidates)}")
    print(f"결과 저장: {OUTPUT_PATH.resolve()}")

    print("\n화면 변화 후보 예시:")

    for candidate in final_candidates[:20]:
        print(candidate)


if __name__ == "__main__":
    main()