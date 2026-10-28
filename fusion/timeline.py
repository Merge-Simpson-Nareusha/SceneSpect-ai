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


def shot_windows(shots):
    """분석 단위 = 숏 전체. start_ms/end_ms를 그대로 쓰므로 컷 경계를 넘지 않는다."""
    return [{"shot_id": s["shot_id"], "start_ms": s["start_ms"], "end_ms": s["end_ms"]} for s in shots]
