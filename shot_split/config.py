"""
[File: config.py]
Description: 비디오 경로, 모델 설정, 탐색 임계값 등 전역 설정값을 관리하는 파일입니다.
"""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_VIDEO_PATH = BASE_DIR / "output" / "videos" / "video.f699.mp4"
DEFAULT_OUTPUT_PATH = BASE_DIR / "output" / "scenes" / "embedding_change_candidates.json"

# 1차 탐색: 0.2초 간격
INTERVAL = 0.2

# CLIP 유사도 임계값
# ASSUMPTION: 0.88/0.62는 658초 영상 1개 기준이며 정답 컷 라벨로 검증하지 않았다.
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
REFINE_HISTOGRAM_WEIGHT = 0.6
REFINE_PIXEL_WEIGHT = 0.4

MODEL_NAME = "openai/clip-vit-base-patch32"
BATCH_SIZE = 16

GROUND_TRUTH_TIMESTAMPS = []
# CONTRACT: 정답 컷 평가 허용오차 0.5초. GROUND_TRUTH_TIMESTAMPS가 비면 평가하지 않는다.
MATCH_TOLERANCE = 0.5