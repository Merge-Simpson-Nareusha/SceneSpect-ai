"""YAMNet 적용/미적용 비교. python -m fusion.ablation RESULT.json LABELS.json  또는  RESULTS_DIR LABELS_DIR [--shots shots.json] [--sweep 0.1,0.3]"""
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
    gated = {i for i in cand if status[i] == "audio_supported"} if audio_ran else None  # 인터페이스에 제시되는 숏
    return {
        "gated_rows": None if gated is None else len(gated),
        "gated_precision": None if gated is None else _rate(len(gated & pos), len(gated)),
        "gated_recall": None if gated is None else _rate(len(gated & pos), len(pos)),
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


def evaluate_dirs(results_dir, labels_dir, threshold=None, audio_threshold=None, reference_shots=None, tol_ms=100):
    """같은 이름(K001.json)의 결과·라벨 파일을 짝지어 합산 지표를 낸다.
    숏이 라벨과 맞지 않는 클립은 건너뛰고 skipped_clips에 이유를 남긴다. reference_shots({클립: 숏 목록})가 있으면 구간도 tol_ms 안에서 비교한다."""
    load = lambda p: json.loads(Path(p).read_text(encoding="utf-8"))
    results, labels, skipped = {}, {}, []
    for path in sorted(Path(results_dir).glob("*.json")):
        cid, lab = path.stem, Path(labels_dir) / path.name
        if not lab.exists():
            skipped.append({"clip": cid, "reason": "라벨 없음"})
            continue
        r, l = load(path), load(lab)
        if {s["shot_id"] for s in r["shots"]} != set(l):
            skipped.append({"clip": cid, "reason": "숏 ID 불일치"})
            continue
        if reference_shots is not None and not _same_shots(r["shots"], reference_shots.get(cid), tol_ms):
            skipped.append({"clip": cid, "reason": "숏 구간 불일치"})
            continue
        results[cid], labels[cid] = r, l
    if not results:
        raise ValueError(f"평가할 클립이 없다: {skipped}")
    merged, merged_labels = pool(results, labels)
    return {"clips": len(results), "skipped_clips": skipped, **ablate(merged, merged_labels, threshold, audio_threshold)}


def _same_shots(shots, reference, tol_ms):
    if reference is None or len(shots) != len(reference):
        return False
    return all(a["shot_id"] == b["shot_id"] and abs(a["start_ms"] - b["start_ms"]) <= tol_ms and abs(a["end_ms"] - b["end_ms"]) <= tol_ms
               for a, b in zip(shots, reference))


def sweep_dirs(results_dir, labels_dir, audio_thresholds, **kwargs):
    """audio_threshold마다 evaluate_dirs를 돌린다. 모델을 다시 돌리지 않고 JSON만 읽는다."""
    return [evaluate_dirs(results_dir, labels_dir, audio_threshold=t, **kwargs) for t in audio_thresholds]


def evaluate_files(result_path, labels_path, threshold=None):
    load = lambda p: json.loads(Path(p).read_text(encoding="utf-8"))
    return ablate(load(result_path), load(labels_path), threshold)


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser()
    p.add_argument("results")
    p.add_argument("labels")
    p.add_argument("--shots", type=Path, help="라벨링 때의 shots.json. 주면 숏 구간도 비교한다")
    p.add_argument("--sweep", help="쉼표로 구분한 audio_threshold 목록 예: 0.05,0.1,0.3")
    a = p.parse_args()
    ref = json.loads(a.shots.read_text(encoding="utf-8")) if a.shots else None
    if Path(a.results).is_dir() and a.sweep:
        out = sweep_dirs(a.results, a.labels, [float(x) for x in a.sweep.split(",")], reference_shots=ref)
    elif Path(a.results).is_dir():
        out = evaluate_dirs(a.results, a.labels, reference_shots=ref)
    else:
        out = evaluate_files(a.results, a.labels)
    print(json.dumps(out, ensure_ascii=False, indent=2))
