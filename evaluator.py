import numpy as np


def evaluate(predicted, ground_truth, tolerance):
    if not ground_truth:
        return {"evaluated": False}

    preds = sorted(float(x) for x in predicted)
    truths = sorted(float(x) for x in ground_truth)

    # 오차가 작은 쌍부터 1:1 매칭함
    pairs = sorted(
        (abs(p - t), pi, ti)
        for pi, p in enumerate(preds)
        for ti, t in enumerate(truths)
        if abs(p - t) <= tolerance
    )

    used_p, used_t, errors = set(), set(), []
    for err, pi, ti in pairs:
        if pi in used_p or ti in used_t:
            continue
        used_p.add(pi)
        used_t.add(ti)
        errors.append(err)

    tp = len(errors)
    precision = tp / len(preds) if preds else 0.0
    recall = tp / len(truths)
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0

    return {
        "evaluated": True,
        "tolerance": tolerance,
        "true_positive": tp,
        "false_positive": len(preds) - tp,
        "false_negative": len(truths) - tp,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "mae": round(float(np.mean(errors)), 4) if errors else None,
    }
