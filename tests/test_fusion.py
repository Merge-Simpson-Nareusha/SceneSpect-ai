from fusion.evidence import build_events, overlap_ms
from fusion.timeline import shots_from_cuts, shot_windows


def test_shots_from_cuts():
    shots = shots_from_cuts([2.0, 2.0, 0.0, 99.0, 5.0], 10.0)
    assert [(s["start_ms"], s["end_ms"]) for s in shots] == [(0, 2000), (2000, 5000), (5000, 10000)]


def test_analysis_window_is_whole_shot():
    shots = shots_from_cuts([2.0, 12.5], 20.0)  # 2s, 10.5s, 7.5s: 5초 초과 숏도 쪼개지 않는다
    ws = shot_windows(shots)
    assert [(w["shot_id"], w["start_ms"], w["end_ms"]) for w in ws] == \
        [(s["shot_id"], s["start_ms"], s["end_ms"]) for s in shots]
    assert [w["end_ms"] - w["start_ms"] for w in ws] == [2000, 10500, 7500]
    assert all(w["start_ms"] >= 0 and w["end_ms"] <= 20000 for w in ws)


def test_overlap():
    assert overlap_ms({"start_ms": 0, "end_ms": 10}, {"start_ms": 10, "end_ms": 20}) == 0
    assert overlap_ms({"start_ms": 0, "end_ms": 10}, {"start_ms": 5, "end_ms": 20}) == 5


SHOTS = [{"shot_id": "S1", "start_ms": 0, "end_ms": 1000}, {"shot_id": "S2", "start_ms": 1000, "end_ms": 2000}]
WIN = [{"shot_id": "S1", "start_ms": 0, "end_ms": 1000, "score": 0.9},
       {"shot_id": "S2", "start_ms": 1000, "end_ms": 2000, "score": 0.1}]


def test_status_visual_only_audio_supported_not_run():
    hit = [{"start_ms": 500, "end_ms": 1500, "label": "x", "score": 1}]
    assert build_events(SHOTS, WIN, [], [], 0.5, True)[0]["evidence_status"] == "visual_only"
    assert build_events(SHOTS, WIN, hit, [], 0.5, True)[0]["evidence_status"] == "audio_supported"
    assert build_events(SHOTS, WIN, hit, [], 0.5, False)[0]["evidence_status"] == "audio_not_run"


def test_audio_in_other_shot_is_not_promoted():
    p = [{"start_ms": 1100, "end_ms": 1500, "label": "x", "score": 1}]  # S2: 영상 후보 없음
    ev = build_events(SHOTS, WIN, p, [], 0.5, True)
    assert [e["event_type"] for e in ev] == ["physical_violence_candidate", "unverified_impact"]
    assert ev[0]["evidence_status"] == "visual_only" and ev[1]["evidence_status"] == "audio_only_unverified"


def test_patch_crossing_cut_does_not_support_other_shot():
    p = [{"start_ms": 900, "end_ms": 1100, "label": "x", "score": 1}]
    win = [{"shot_id": "S2", "start_ms": 1000, "end_ms": 2000, "score": 0.9}]
    ev = build_events(SHOTS, win, p, [], 0.5, True)  # 패치 900~1100이 컷(1000)에 걸침
    assert (ev[0]["shot_id"], ev[0]["end_ms"], ev[0]["evidence_status"]) == ("S1", 1000, "audio_only_unverified")
    assert (ev[1]["shot_id"], ev[1]["evidence_status"]) == ("S2", "audio_supported")


def test_transcript_attached_not_event():
    seg = [{"start_ms": 0, "end_ms": 300, "text": "야"}]
    ev = build_events(SHOTS, WIN, [], seg, 0.5, True)
    assert ev[0]["transcript_span"] == seg and len(ev) == 1


from fusion.visual import sample_windows, shot_frame_range, stride_for


def test_stride_follows_fps():
    assert [stride_for(f) for f in (24, 30, 60)] == [8, 10, 20]
    assert all(abs(stride_for(f) / f - 0.331) < 0.03 for f in (24, 30, 60))


def test_short_shot_is_uniform_single_clip():
    (c,) = sample_windows(0, 44, stride_for(30))  # 1.5초
    assert len(c) == 16 and c[0] == 0 and c[-1] == 44


def test_long_shot_splits_into_stride_clips():
    cl = sample_windows(0, 359, 10)  # 12초 @30fps
    assert len(cl) >= 2 and all(len(c) == 16 for c in cl)
    assert all(b - a == 10 for c in cl for a, b in zip(c, c[1:]))
    assert cl[-1][-1] == 359 and cl[1][0] == 160  # 앞 서브클립은 겹치지 않고 이어짐


def test_range_clamped_to_frame_count():
    assert shot_frame_range(0, 20000, 30, 150) == (0, 149)
    assert shot_frame_range(9000, 10000, 30, 150) == (149, 149)
