"""Late Fusion: 261015-04 §4 표. 점수 가중합 없이 구간 겹침만 본다."""


# ASSUMPTION: 0.3은 임시값. YAMNet 확률은 sigmoid이며 validation(261106-03)으로 정하지 않았다.
AUDIO_THRESHOLD = 0.3


def overlap_ms(a, b):
    return max(0, min(a["end_ms"], b["end_ms"]) - max(a["start_ms"], b["start_ms"]))


def _row(shot_id, start, end, event_type, status, score, audio, spans):
    return {
        "shot_id": shot_id, "start_ms": start, "end_ms": end,
        "event_type": event_type, "rule_ids": [],  # pose 규칙 보류
        "evidence_status": status, "visual_score": score,
        "audio_events": audio, "transcript_span": spans,
        "review_status": "pending",
    }


def build_events(shots, windows, patches, segments, threshold, audio_ran, audio_threshold=AUDIO_THRESHOLD):
    """windows: [{shot_id,start_ms,end_ms,score}]. 겹침은 같은 숏 안에서만 계산한다.
    위협 발화(R-VERBAL)는 수정 중이라 행을 만들지 않고 전사 구간만 붙인다."""
    rows, covered = [], set()
    patches = [p for p in patches if p["score"] >= audio_threshold]  # 충격 클래스 점수가 낮은 패치는 근거가 아니다
    for w in windows:
        if w["score"] < threshold:
            continue
        covered.add(w["shot_id"])
        hit = [p for p in patches if overlap_ms(w, p) > 0]  # 분석 구간=숏이므로 컷 너머 겹침은 세지 않음
        status = "audio_not_run" if not audio_ran else ("audio_supported" if hit else "visual_only")
        spans = [s for s in segments if overlap_ms(w, s) > 0]
        rows.append(_row(w["shot_id"], w["start_ms"], w["end_ms"],
                         "physical_violence_candidate", status, w["score"], hit, spans))
    if audio_ran:  # 영상 후보가 없는 숏의 음향은 후보로 승격하지 않고 기록만
        for shot in shots:
            if shot["shot_id"] in covered:
                continue
            groups = []  # [start, end, patches]
            for p in sorted((p for p in patches if overlap_ms(shot, p) > 0), key=lambda p: p["start_ms"]):
                start, end = max(p["start_ms"], shot["start_ms"]), min(p["end_ms"], shot["end_ms"])
                if groups and start <= groups[-1][1]:  # 홉 0.48s로 겹친 패치는 한 이벤트로 병합
                    groups[-1][1] = max(groups[-1][1], end)
                    groups[-1][2].append(p)
                else:
                    groups.append([start, end, [p]])
            spans = [s for s in segments if overlap_ms(shot, s) > 0]
            for start, end, ps in groups:
                rows.append(_row(shot["shot_id"], start, end, "unverified_impact",
                                 "audio_only_unverified", None, ps, spans))
    return sorted(rows, key=lambda r: (r["start_ms"], r["end_ms"]))


def split_presented(events):
    """게이트: 영상·음향이 모두 폭력을 가리키는 audio_supported만 인터페이스에 제시한다. (제시, 보류)를 반환한다.
    WHY: 보류 행도 버리지 않아야 ablation·사후 검토에서 영상 단독 후보를 되찾을 수 있다."""
    return ([e for e in events if e["evidence_status"] == "audio_supported"],
            [e for e in events if e["evidence_status"] != "audio_supported"])
