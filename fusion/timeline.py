def to_ms(seconds):
    return round(seconds * 1000)


def shots_from_cuts(cuts_sec, duration_sec):
    """컷 시각 → 연속 숏 구간. 범위 밖·중복 컷은 버리고 0ms 숏은 만들지 않는다."""
    end = to_ms(duration_sec)
    bounds = sorted({to_ms(c) for c in cuts_sec if 0 < to_ms(c) < end})
    edges = [0, *bounds, end]
    return [
        {"shot_id": f"S{i:04d}", "start_ms": a, "end_ms": b}
        for i, (a, b) in enumerate(zip(edges, edges[1:]), 1)
    ]


def windows_in_shot(shot, window_ms):
    """숏 안에서만 window_ms 단위로 분할 (컷 경계를 넘지 않음)."""
    out = []
    for start in range(shot["start_ms"], shot["end_ms"], window_ms):
        out.append({"shot_id": shot["shot_id"], "start_ms": start,
                    "end_ms": min(start + window_ms, shot["end_ms"])})
    return out
