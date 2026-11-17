"""main.py의 탐지 단계만 함수로 노출 (CLI·JSON 저장 없음)"""

from transformers import CLIPModel, CLIPProcessor

from .config import MODEL_NAME
from .detector import (
    detect_changes,
    extract_video_features,
    merge_nearby_candidates,
    refine_candidates,
)
from .utils import get_device


def detect(video_path):
    """영상 → (컷 시각 목록[초], 영상 길이[초]). 숏 분할 성능은 미검증."""
    device = get_device()
    processor = CLIPProcessor.from_pretrained(MODEL_NAME)
    model = CLIPModel.from_pretrained(MODEL_NAME).to(device)
    embeddings, histograms, timestamps, duration, fps = extract_video_features(
        video_path, model, processor, device
    )
    if len(timestamps) < 2:
        raise RuntimeError("비교할 프레임이 부족합니다.")
    coarse = merge_nearby_candidates(detect_changes(embeddings, histograms, timestamps))
    final = refine_candidates(coarse, video_path, fps, duration)
    return [c["timestamp"] for c in final], duration
