"""
[File: main.py]
Description: 각 모듈(config, utils, detector, evaluator)을 임포트하여 전체 장면 전환 탐지 파이프라인의 실행을 조율하고 결과를 저장하는 메인 파일입니다.
"""

import argparse
import json
import time
from pathlib import Path
from transformers import CLIPModel, CLIPProcessor

from .config import (
    BASE_DIR,
    DEFAULT_VIDEO_PATH,
    DEFAULT_OUTPUT_PATH,
    INTERVAL,
    CLIP_SIMILARITY_THRESHOLD,
    HISTOGRAM_DISTANCE_THRESHOLD,
    MERGE_WINDOW,
    REFINE_WINDOW,
    MODEL_NAME,
    GROUND_TRUTH_TIMESTAMPS,
    MATCH_TOLERANCE
)
from .utils import get_device
from .detector import (
    extract_frames,
    extract_embeddings,
    detect_changes,
    merge_nearby_candidates,
    refine_candidates
)
from .evaluator import evaluate_results


def main():
    parser = argparse.ArgumentParser(
        description="영상 파일의 장면 전환 후보 시점을 탐지합니다."
    )
    parser.add_argument(
        "video",
        nargs="?",
        help="분석할 영상 파일 경로",
    )
    parser.add_argument(
        "--output",
        help="결과 JSON 저장 경로 (선택 사항)",
    )
    args = parser.parse_args()

    video_path = (
        Path(args.video).expanduser().resolve()
        if args.video
        else DEFAULT_VIDEO_PATH
    )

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

    del frames

    raw_candidates = detect_changes(
        embeddings,
        histograms,
        timestamps
    )

    coarse_candidates = merge_nearby_candidates(
        raw_candidates
    )

    final_candidates = refine_candidates(
        coarse_candidates,
        video_path,
        fps,
        duration
    )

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