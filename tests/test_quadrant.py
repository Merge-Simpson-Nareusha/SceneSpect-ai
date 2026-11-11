import json

from fusion.quadrant import assign_cases, build_payload


def _result(scores, patches, yamnet=True, track=True):
    shots = [{"shot_id": f"S{i}", "start_ms": i * 1000, "end_ms": (i + 1) * 1000} for i in range(len(scores))]
    return {"shots": shots,
            "windows": [{**s, "score": sc} for s, sc in zip(shots, scores)],
            "audio_patches": patches,
            "settings": {"threshold": 0.5, "audio_threshold": 0.3, "yamnet": yamnet, "audio_track": track}}


def P(start, score):
    return {"start_ms": start, "end_ms": start + 960, "label": "Slam", "score": score}


def test_four_cases_and_boundaries():
    r = _result([0.9, 0.9, 0.1, 0.1, 0.5], [P(0, 0.8), P(2000, 0.8), P(4000, 0.3)])
    # S0 V+A+, S1 V+A-, S2 V-A+, S3 V-A-, S4 경계(영상=thr, 음향=audio_thr) → C1
    assert [c["case"] for c in assign_cases(r)] == ["C1", "C2", "C3", "C4", "C1"]


def test_low_patch_does_not_count_as_audio():
    assert assign_cases(_result([0.9], [P(0, 0.29)]))[0]["case"] == "C2"


def test_no_audio_is_c0_and_failed_window_is_kept():
    assert assign_cases(_result([0.9], [], track=False))[0]["case"] == "C0"
    assert assign_cases(_result([0.9], [], yamnet=False))[0]["case"] == "C0"
    r = _result([None], [])
    assert assign_cases(r)[0]["case"] == "decode_failed"


def test_patch_in_other_shot_is_ignored():
    assert assign_cases(_result([0.9, 0.1], [P(1000, 0.9)]))[0]["case"] == "C2"


def test_payload_is_json_with_cases_and_hash(tmp_path):
    d = tmp_path / "K1.json"
    d.write_text(json.dumps(_result([0.9], [P(0, 0.8)])), encoding="utf-8")
    p = build_payload({"K1": d}, {"K1": "fight"})
    assert p["clips"][0]["cases"][0]["case"] == "C1" and p["counts"]["C1"] == 1
    assert len(p["clips"][0]["sha256"]) == 64
    json.dumps(p)
