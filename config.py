MODEL_NAME = "openai/clip-vit-base-patch32"
BATCH_SIZE = 16

# 1차 탐색
INTERVAL = 0.2                       # 샘플링 간격(초)
CLIP_SIMILARITY_THRESHOLD = 0.88
HISTOGRAM_DISTANCE_THRESHOLD = 0.62
HISTOGRAM_MIN_DISTANCE = 0.15        # CLIP 변화와 함께 볼 때의 최소 히스토그램 변화량
MERGE_WINDOW = 0.35                  # 가까운 후보 병합 간격(초)

# 2차 정밀 탐색
REFINE_WINDOW = 0.25                 # 후보 앞뒤 탐색 범위(초)
REFINE_HISTOGRAM_WEIGHT = 0.6
REFINE_PIXEL_WEIGHT = 0.4

# 평가
GROUND_TRUTH_TIMESTAMPS = []         # 예: [6.067, 10.067, 14.067]
MATCH_TOLERANCE = 0.5                # 정답과 이 값 이내 차이면 일치로 판단함
