"""main.py의 탐지 단계만 함수로 노출 (CLI·JSON 저장 없음)"""

from transformers import CLIPModel, CLIPProcessor

from .config import MODEL_NAME
from .detector import (
    detect_video_changes,
    merge_nearby_candidates,
    refine_candidates,
)
from .utils import get_device


def detect(video_path):
    """영상 → (컷 시각 목록[초], 영상 길이[초]). 숏 분할 성능은 미검증."""
    device = get_device()
    processor = CLIPProcessor.from_pretrained(MODEL_NAME)
    model = CLIPModel.from_pretrained(MODEL_NAME).to(device)
    candidates, duration, fps = detect_video_changes(
        video_path, model, processor, device
    )
    coarse = merge_nearby_candidates(candidates)
    final = refine_candidates(coarse, video_path, fps, duration)
    return [c["timestamp"] for c in final], duration
