import time
import json
from transformers import CLIPModel, CLIPProcessor
from config import VIDEO_PATH, OUTPUT_PATH, MODEL_NAME, GROUND_TRUTH_TIMESTAMPS, MATCH_TOLERANCE, INTERVAL
from utils import get_device
from detector import extract_frames, extract_embeddings, detect_changes, merge_nearby_candidates, refine_candidates
from evaluator import evaluate_results

def main():
    start_time = time.perf_counter()
    device = get_device()
    
    processor = CLIPProcessor.from_pretrained(MODEL_NAME)
    model = CLIPModel.from_pretrained(MODEL_NAME).to(device)

    frames, histograms, timestamps, duration, fps = extract_frames(VIDEO_PATH)
    embeddings = extract_embeddings(frames, model, processor, device)
    del frames

    raw_candidates = detect_changes(embeddings, histograms, timestamps)
    coarse_candidates = merge_nearby_candidates(raw_candidates)
    final_candidates = refine_candidates(coarse_candidates, VIDEO_PATH, fps, duration)

    evaluation = evaluate_results(
        [item["timestamp"] for item in final_candidates],
        GROUND_TRUTH_TIMESTAMPS,
        MATCH_TOLERANCE
    )
    
    # 결과 저장 및 출력 로직...
    print("\n========== 분석 완료 ==========")

if __name__ == "__main__":
    main()