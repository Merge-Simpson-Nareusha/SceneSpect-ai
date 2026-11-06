"""YAMNet 적용/미적용 비교. python -m fusion.ablation RESULT.json LABELS.json  또는  RESULTS_DIR LABELS_DIR (LABELS: {"S0001": true, ...})"""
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


def pool(results, labels, gap_ms=1000):
    """클립 여러 개를 시간축에 이어 붙여 하나의 결과로 합친다. 패치가 클립을 넘나들지 않도록 gap을 둔다."""
    merged = {"shots": [], "windows": [], "audio_patches": [], "settings": next(iter(results.values()))["settings"]}
    merged_labels, offset = {}, 0
    for cid in sorted(results):
        r = results[cid]
        shift = lambda x: {**x, "start_ms": x["start_ms"] + offset, "end_ms": x["end_ms"] + offset}
        merged["shots"] += [{**shift(s), "shot_id": f"{cid}/{s['shot_id']}"} for s in r["shots"]]
        merged["windows"] += [{**shift(w), "shot_id": f"{cid}/{w['shot_id']}"} for w in r["windows"]]
        merged["audio_patches"] += [shift(p) for p in r["audio_patches"]]
        merged_labels.update({f"{cid}/{k}": v for k, v in labels[cid].items()})
        offset += max(s["end_ms"] for s in r["shots"]) + gap_ms
    return merged, merged_labels


def evaluate_dirs(results_dir, labels_dir, threshold=None, audio_threshold=None):
    """같은 이름(K001.json)의 결과·라벨 파일을 짝지어 합산 지표를 낸다."""
    load = lambda p: json.loads(Path(p).read_text(encoding="utf-8"))
    names = sorted(p.name for p in Path(results_dir).glob("*.json") if (Path(labels_dir) / p.name).exists())
    if not names:
        raise ValueError("짝이 맞는 결과·라벨 파일이 없다")
    merged, labels = pool({n[:-5]: load(Path(results_dir) / n) for n in names},
                          {n[:-5]: load(Path(labels_dir) / n) for n in names})
    return {"clips": len(names), **ablate(merged, labels, threshold, audio_threshold)}


def evaluate_files(result_path, labels_path, threshold=None):
    load = lambda p: json.loads(Path(p).read_text(encoding="utf-8"))
    return ablate(load(result_path), load(labels_path), threshold)


if __name__ == "__main__":
    first = Path(sys.argv[1])
    out = evaluate_dirs(*sys.argv[1:3]) if first.is_dir() else evaluate_files(*sys.argv[1:3])
    print(json.dumps(out, ensure_ascii=False, indent=2))
