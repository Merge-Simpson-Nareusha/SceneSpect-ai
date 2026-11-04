"""manifest 클립 → 점수 → 분류 지표. 사용: python -m pose_rules.evaluate MANIFEST MODEL OUT.json [split ...]"""
import json
import sys
from pathlib import Path

import numpy as np

from .cache import load_or_extract
from .classify import predict, score_clip
from .config import Config


def metrics(labels, scores, cfg: Config = Config()):
    y, s = np.array(labels), np.array(scores)
    p = (s >= cfg.tau).astype(int)
    tp, fp = int(((p == 1) & (y == 1)).sum()), int(((p == 1) & (y == 0)).sum())
    fn, tn = int(((p == 0) & (y == 1)).sum()), int(((p == 0) & (y == 0)).sum())
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    # CONTRACT: ROC-AUC는 양성·음성 쌍 비교(동점 0.5)로 직접 계산하고 한쪽 클래스가 없으면 None.
    pos, neg = s[y == 1], s[y == 0]
    auc = (
        float(np.mean([(a > b) + 0.5 * (a == b) for a in pos for b in neg])) if len(pos) and len(neg) else None
    )
    return {"n": len(y), "accuracy": (tp + tn) / len(y), "precision": prec, "recall": rec, "f1": f1,
            "roc_auc": auc, "confusion_matrix": {"tp": tp, "fp": fp, "fn": fn, "tn": tn}}


def run(manifest, model, out, splits=("test",), cfg: Config = Config(), cache_dir="pose_cache", device=None):
    root = Path(manifest).parent.parent
    rows = [r for r in map(json.loads, Path(manifest).read_text().splitlines()) if r["split"] in splits]
    clips = []
    for r in rows:
        frames, dt = load_or_extract(root / r["file_path"], model, cache_dir, cfg.target_fps, device)
        score, parts = score_clip(frames, dt, cfg)
        clips.append({"clip_id": r["clip_id"], "label": r["label"], "score": score, "pred": predict(score, cfg), "rules": parts})
    result = {"splits": list(splits), "tau": cfg.tau, "metrics": metrics([c["label"] for c in clips], [c["score"] for c in clips], cfg), "clips": clips}
    Path(out).write_text(json.dumps(result, ensure_ascii=False, indent=2))
    return result


if __name__ == "__main__":
    run(sys.argv[1], sys.argv[2], sys.argv[3], tuple(sys.argv[4:]) or ("test",))
