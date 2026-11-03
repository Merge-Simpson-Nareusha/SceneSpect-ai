"""
[File: evaluator.py]
Description: 정답 전환 시점(Ground Truth)과 검출된 예측 시점을 비교하여 Precision, Recall, F1-score 등 성능 지표를 평가하는 파일입니다.
"""

import numpy as np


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