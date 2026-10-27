import numpy as np

def evaluate_results(predicted, ground_truth, tolerance):
    if not ground_truth:
        return {
            "evaluated": False,
            "reason": "정답 전환 시점이 입력되지 않았습니다."
        }
    # (기존 evaluate_results 내부 코드 작성)
    pass