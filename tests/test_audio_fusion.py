"""YAMNet 부재·구현 시 fusion 음향 경로의 구조 검증. xfail(strict)는 알려진 구조 결함이며 수정되면 XPASS로 실패해 표시를 제거하게 한다."""
import json
import sys
import types
from pathlib import Path

import pytest

from fusion.evidence import build_events

SHOTS = [{"shot_id": "S1", "start_ms": 0, "end_ms": 1000}, {"shot_id": "S2", "start_ms": 1000, "end_ms": 2000}]
HIT_S1 = [{"shot_id": "S1", "start_ms": 0, "end_ms": 1000, "score": 0.9}]
NONE_S1 = [{"shot_id": "S1", "start_ms": 0, "end_ms": 1000, "score": 0.1}]


def patch(start, end, label="Thump, thud", score=0.8):
    return {"start_ms": start, "end_ms": end, "label": label, "score": score}


def test_unavailable_marks_audio_not_run():
    assert build_events(SHOTS, HIT_S1, [], [], 0.5, False)[0]["evidence_status"] == "audio_not_run"


def test_patch_touching_boundary_does_not_support():
    ev = build_events(SHOTS, HIT_S1, [patch(1000, 1960)], [], 0.5, True)
    assert ev[0]["evidence_status"] == "visual_only"


def test_low_score_patch_in_quiet_shot_makes_no_event():
    ev = build_events(SHOTS, NONE_S1, [patch(0, 960, "Silence", 0.05)], [], 0.5, True)
    assert ev == []


def test_overlapping_patches_merge_into_one_unverified_event():
    ps = [patch(0, 960), patch(480, 1000)]  # hop 0.48s로 겹친 두 패치(두 번째는 컷에서 잘림)
    ev = build_events(SHOTS, NONE_S1, ps, [], 0.5, True)
    assert [(e["start_ms"], e["end_ms"], len(e["audio_events"])) for e in ev] == [(0, 1000, 2)]


def test_separate_patches_stay_separate_events():
    ev = build_events(SHOTS, NONE_S1, [patch(0, 300), patch(600, 900)], [], 0.5, True)
    assert [(e["start_ms"], e["end_ms"]) for e in ev] == [(0, 300), (600, 900)]


def test_patches_from_scores_grid_and_clip():
    from audio_events.yamnet import patches_from_scores
    names = ["Slam", "Shout"]
    ps = patches_from_scores([[0.9, 0.1], [0.2, 0.8], [0.6, 0.4]], names, 1700)
    assert [(p["start_ms"], p["end_ms"], p["label"]) for p in ps] == [(0, 960, "Slam"), (480, 1440, "Shout"), (960, 1700, "Slam")]


def test_run_rejects_non_16k_mono(tmp_path):
    sf = pytest.importorskip("soundfile")
    from audio_events import yamnet
    wav = tmp_path / "a.wav"
    sf.write(wav, [0.0] * 8000, 8000)
    with pytest.raises(ValueError):
        yamnet.run(wav)


def test_patch_at_audio_threshold_supports_and_below_does_not():
    from fusion.evidence import AUDIO_THRESHOLD
    at = build_events(SHOTS, HIT_S1, [patch(0, 960, "Slam", AUDIO_THRESHOLD)], [], 0.5, True)
    below = build_events(SHOTS, HIT_S1, [patch(0, 960, "Slam", AUDIO_THRESHOLD - 0.01)], [], 0.5, True)
    assert (at[0]["evidence_status"], below[0]["evidence_status"]) == ("audio_supported", "visual_only")


def test_audio_threshold_argument_overrides_default():
    ev = build_events(SHOTS, HIT_S1, [patch(0, 960, "Slam", 0.6)], [], 0.5, True, audio_threshold=0.7)
    assert ev[0]["evidence_status"] == "visual_only"


def _run_main(monkeypatch, tmp_path, argv_extra, media_has_audio):
    """무거운 의존성을 가짜로 바꿔 fusion.run.main()을 실제 흐름대로 실행한다."""
    from audio_events import yamnet
    calls = []
    monkeypatch.setattr(yamnet, "AVAILABLE", True)
    monkeypatch.setattr(yamnet, "run", lambda wav: calls.append(wav) or [patch(0, 960)])
    monkeypatch.setattr(yamnet, "run_shots", lambda wav, shots: (calls.append(wav) or [patch(0, 960)], []))
    fake = {
        "torch": types.SimpleNamespace(cuda=types.SimpleNamespace(is_available=lambda: False),
                                       device=lambda s: types.SimpleNamespace(type=s)),
        "shot_split.api": types.SimpleNamespace(detect=lambda v: ([], 2.0)),
        "fusion.visual": types.SimpleNamespace(
            CLIP_LEN=16, TRAIN_STRIDE_SEC=0.5, load_model=lambda c, d: object(),
            probe_video=lambda v: {"fps": 30.0},
            score_windows=lambda m, v, w, d: [dict(x, score=0.9) for x in w],
            stride_for=lambda fps: 15),
        "speech.config": types.SimpleNamespace(WHISPER_DEVICE="cpu"),
    }
    for name, mod in fake.items():
        monkeypatch.setitem(sys.modules, name, mod)
    import fusion.run as run
    wav = tmp_path / "audio.wav"
    monkeypatch.setattr(run, "prepare_audio", lambda v, w: wav if media_has_audio else None)
    monkeypatch.setattr(run, "transcribe", lambda w, s, work: [])
    out = tmp_path / "out.json"
    monkeypatch.setattr(sys, "argv", ["run", "v.mp4", "--ckpt", "c.pt", "--out", str(out), *argv_extra])
    run.main()
    return json.loads(out.read_text(encoding="utf-8")), calls


def test_audio_runs_when_speech_enabled(monkeypatch, tmp_path):
    result, calls = _run_main(monkeypatch, tmp_path, [], True)
    assert len(calls) == 1 and result["events"][0]["evidence_status"] == "audio_supported"


def test_skip_speech_does_not_disable_audio(monkeypatch, tmp_path):
    result, calls = _run_main(monkeypatch, tmp_path, ["--skip-speech"], True)
    assert len(calls) == 1 and result["settings"]["audio_track"] is True


@pytest.mark.xfail(strict=True, reason="오디오 트랙 없음과 음향 미실행이 같은 audio_not_run")
def test_no_audio_track_is_distinct_from_not_run(monkeypatch, tmp_path):
    result, _ = _run_main(monkeypatch, tmp_path, [], False)
    assert result["events"][0]["evidence_status"] != "audio_not_run"


def test_split_presented_keeps_only_audio_supported():
    from fusion.evidence import split_presented
    strong = [patch(0, 960, "Slam", 0.9)]
    shown, hidden = split_presented(build_events(SHOTS, HIT_S1, strong, [], 0.5, True))
    assert [e["evidence_status"] for e in shown] == ["audio_supported"] and hidden == []
    shown, hidden = split_presented(build_events(SHOTS, HIT_S1, [], [], 0.5, True))  # 영상만
    assert shown == [] and [e["evidence_status"] for e in hidden] == ["visual_only"]
    shown, hidden = split_presented(build_events(SHOTS, HIT_S1, strong, [], 0.5, False))  # 음향 미실행
    assert shown == [] and [e["evidence_status"] for e in hidden] == ["audio_not_run"]


def test_gate_hides_audio_only_and_no_gate_restores(monkeypatch, tmp_path):
    result, _ = _run_main(monkeypatch, tmp_path, [], False)  # 오디오 트랙 없음
    assert result["events"] == [] and result["suppressed_events"][0]["evidence_status"] == "audio_not_run"
    assert result["settings"]["gate"] == "visual_and_audio"
    result, _ = _run_main(monkeypatch, tmp_path, ["--no-gate"], False)
    assert result["events"][0]["evidence_status"] == "audio_not_run" and result["suppressed_events"] == []
