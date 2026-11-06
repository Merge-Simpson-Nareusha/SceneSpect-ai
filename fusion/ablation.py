"""YAMNet 적용/미적용 비교. python -m fusion.ablation RESULT.json LABELS.json  (LABELS: {"S0001": true, ...})"""
import json
import sys
from pathlib import Path

from .evidence import AUDIO_THRESHOLD, build_events


def _rate(num, den):
    return None if den == 0 else num / den  # 분모 0은 0이 아니라 미정의


def _metrics(events, shots, labels, audio_ran):
    cand = {e["shot_id"] for e in events if e["event_type"] == "physical_violence_candidate"}
    unver = {e["shot_id"] for e in events if e["event_type"] == "unverified_impact"}
    status = {e["shot_id"]: e["evidence_status"] for e in events if e["shot_id"] in cand}
    pos = {s for s in shots if labels[s]}
    pos_c, neg_c = cand & pos, cand - pos
    sup = lambda ids: sum(status[i] == "audio_supported" for i in ids)
    rv = _rate(sup(pos_c), len(pos_c)) if audio_ran else None
    rn = _rate(sup(neg_c), len(neg_c)) if audio_ran else None
    return {
        "candidate_precision": _rate(len(cand & pos), len(cand)),
        "candidate_recall": _rate(len(cand & pos), len(pos)),
        "review_rows": len(events),
        "unverified_violent": len(unver & pos), "unverified_nonviolent": len(unver - pos),
        "supported_rate_violent": rv, "supported_rate_nonviolent": rn,
        "separation": None if rv is None or rn is None else rv - rn,
        "_candidates": sorted(cand),
    }


def ablate(result, labels, threshold=None, audio_threshold=None):
    """같은 영상 점수로 YAMNet 없이/있이 build_events를 돌려 지표를 비교한다."""
    ids = [s["shot_id"] for s in result["shots"]]
    if any(i not in labels for i in ids):
        raise ValueError(f"라벨 없는 숏: {[i for i in ids if i not in labels]}")
    thr = result["settings"]["threshold"] if threshold is None else threshold
    at = result["settings"].get("audio_threshold", AUDIO_THRESHOLD) if audio_threshold is None else audio_threshold
    off = build_events(result["shots"], result["windows"], [], [], thr, False)
    on = build_events(result["shots"], result["windows"], result["audio_patches"], [], thr, True, at)
    a, b = _metrics(off, ids, labels, False), _metrics(on, ids, labels, True)
    same = a.pop("_candidates") == b.pop("_candidates")
    return {"threshold": thr, "audio_threshold": at, "candidates_unchanged": same, "visual_only": a, "with_yamnet": b}


def evaluate_files(result_path, labels_path, threshold=None):
    load = lambda p: json.loads(Path(p).read_text(encoding="utf-8"))
    return ablate(load(result_path), load(labels_path), threshold)


if __name__ == "__main__":
    print(json.dumps(evaluate_files(*sys.argv[1:3]), ensure_ascii=False, indent=2))
