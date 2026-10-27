#Description: 비디오 경로, 모델 설정, 탐색 임계값 등 전역 설정값을 관리하는 파일입니다.
from pathlib import Path

VIDEO_PATH = Path("output/videos/video.f699.mp4")
OUTPUT_PATH = Path("output/scenes/embedding_change_candidates.json")

INTERVAL = 0.2
CLIP_SIMILARITY_THRESHOLD = 0.88
HISTOGRAM_DISTANCE_THRESHOLD = 0.62
HISTOGRAM_MIN_DISTANCE = 0.15
MERGE_WINDOW = 0.35
REFINE_WINDOW = 0.25
REFINE_HISTOGRAM_WEIGHT = 0.6
REFINE_PIXEL_WEIGHT = 0.4

MODEL_NAME = "openai/clip-vit-base-patch32"
BATCH_SIZE = 16

GROUND_TRUTH_TIMESTAMPS = []
MATCH_TOLERANCE = 0.5
