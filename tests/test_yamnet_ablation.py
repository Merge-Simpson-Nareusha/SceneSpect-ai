"""YAMNet 적용/미적용 비교(ablation)와 숏 단위 패치 검증. TDD: 구현 전에 먼저 작성한 테스트."""
import json
import sys
import types
from pathlib import Path

import pytest

from fusion.ablation import ablate, evaluate_files


def win(shot, start, end, score):
    return {"shot_id": shot, "start_ms": start, "end_ms": end, "score": score}


def patch(start, end, label="Thump, thud", score=0.8):
    return {"start_ms": start, "end_ms": end, "label": label, "score": score}


SHOTS = [{"shot_id": f"S{i}", "start_ms": (i - 1) * 1000, "end_ms": i * 1000} for i in (1, 2, 3, 4)]
# S1 폭력+영상 적중+소리, S2 비폭력 오탐(소리 없음), S3 폭력인데 영상 놓침+소리, S4 비폭력+소리만
RESULT = {
    "shots": SHOTS,
    "windows": [win("S1", 0, 1000, 0.9), win("S2", 1000, 2000, 0.8), win("S3", 2000, 3000, 0.1), win("S4", 3000, 4000, 0.1)],
    "audio_patches": [patch(0, 960), patch(2000, 2960), patch(3000, 3960)],
    "settings": {"threshold": 0.5},
}
LABELS = {"S1": True, "S2": False, "S3": True, "S4": False}


def test_candidates_never_change_with_yamnet():
    r = ablate(RESULT, LABELS)
    assert r["candidates_unchanged"] is True
    assert r["visual_only"]["candidate_precision"] == r["with_yamnet"]["candidate_precision"] == 0.5
    assert r["visual_only"]["candidate_recall"] == r["with_yamnet"]["candidate_recall"] == 0.5


def test_yamnet_adds_review_rows_and_rescue_candidates():
    r = ablate(RESULT, LABELS)
    assert (r["visual_only"]["review_rows"], r["with_yamnet"]["review_rows"]) == (2, 4)
    assert r["with_yamnet"]["unverified_violent"] == 1 and r["with_yamnet"]["unverified_nonviolent"] == 1
    assert r["visual_only"]["unverified_violent"] == 0


def test_audio_support_separates_violent_from_nonviolent():
    w = ablate(RESULT, LABELS)["with_yamnet"]
    assert (w["supported_rate_violent"], w["supported_rate_nonviolent"], w["separation"]) == (1.0, 0.0, 1.0)
    assert ablate(RESULT, LABELS)["visual_only"]["separation"] is None


def test_undefined_metrics_are_none_not_zero():
    r = ablate(RESULT, {k: False for k in LABELS})
    assert r["with_yamnet"]["candidate_recall"] is None and r["with_yamnet"]["supported_rate_violent"] is None


def test_missing_label_is_an_error():
    with pytest.raises(ValueError):
        ablate(RESULT, {"S1": True})


def test_evaluate_files_roundtrip(tmp_path):
    (tmp_path / "r.json").write_text(json.dumps(RESULT), encoding="utf-8")
    (tmp_path / "l.json").write_text(json.dumps(LABELS), encoding="utf-8")
    assert evaluate_files(tmp_path / "r.json", tmp_path / "l.json")["candidates_unchanged"] is True


def _frames(samples_len, rate=16000):
    """YAMNet 규칙: 길이 T → floor((T-0.96)/0.48)+1 프레임. 마지막 프레임 이후 자투리는 없다."""
    ms = samples_len * 1000 / rate
    n = int((ms - 960) // 480) + 1 if ms >= 960 else 1  # 짧은 입력도 모델은 1프레임(패딩)을 낸다고 가정
    return [[0.9, 0.1]] * n, ["Slam", "Speech"]


def test_shot_unit_patches_never_cross_cut_and_use_absolute_ms(monkeypatch):
    from audio_events import yamnet
    monkeypatch.setattr(yamnet, "_scores", lambda samples: _frames(len(samples)))
    shots = [{"shot_id": "S1", "start_ms": 0, "end_ms": 1500}, {"shot_id": "S2", "start_ms": 1500, "end_ms": 3000}]
    patches, short = yamnet.patches_by_shot([0.0] * 48000, 16000, shots)
    assert short == []
    assert all(p["end_ms"] <= 1500 for p in patches if p["start_ms"] < 1500)
    assert [(p["start_ms"], p["end_ms"]) for p in patches] == [(0, 960), (480, 1440), (1500, 2460), (1980, 2940)]


def test_whole_wav_grid_crosses_cut_but_shot_unit_does_not(monkeypatch):
    from audio_events import yamnet
    whole = yamnet.patches_from_scores([[0.9, 0.1]] * 3, ["Slam", "Speech"], 2000)  # 0~960, 480~1440, 960~1920
    assert any(p["start_ms"] < 1000 < p["end_ms"] for p in whole)
    monkeypatch.setattr(yamnet, "_scores", lambda samples: _frames(len(samples)))
    shots = [{"shot_id": "S1", "start_ms": 0, "end_ms": 1000}, {"shot_id": "S2", "start_ms": 1000, "end_ms": 2000}]
    by_shot, _ = yamnet.patches_by_shot([0.0] * 32000, 16000, shots)
    assert not any(p["start_ms"] < 1000 < p["end_ms"] for p in by_shot)


def test_shot_shorter_than_one_patch_is_skipped_and_reported(monkeypatch):
    from audio_events import yamnet
    monkeypatch.setattr(yamnet, "_scores", lambda samples: _frames(len(samples)))
    shots = [{"shot_id": "S1", "start_ms": 0, "end_ms": 900}, {"shot_id": "S2", "start_ms": 900, "end_ms": 2000}]
    patches, short = yamnet.patches_by_shot([0.0] * 32000, 16000, shots)
    assert short == ["S1"] and all(p["start_ms"] >= 900 for p in patches)


def _run_main(monkeypatch, tmp_path, extra):
    from audio_events import yamnet
    calls = {"shot": 0, "whole": 0}
    monkeypatch.setattr(yamnet, "AVAILABLE", True)
    monkeypatch.setattr(yamnet, "run", lambda wav: calls.__setitem__("whole", calls["whole"] + 1) or [patch(0, 960)])
    monkeypatch.setattr(yamnet, "run_shots", lambda wav, shots: calls.__setitem__("shot", calls["shot"] + 1) or ([patch(0, 960)], ["S0009"]))
    fake = {
        "torch": types.SimpleNamespace(cuda=types.SimpleNamespace(is_available=lambda: False), device=lambda s: types.SimpleNamespace(type=s)),
        "shot_split.api": types.SimpleNamespace(detect=lambda v: ([], 2.0)),
        "fusion.visual": types.SimpleNamespace(
            CLIP_LEN=16, TRAIN_STRIDE_SEC=0.5, load_model=lambda c, d: object(), probe_video=lambda v: {"fps": 30.0},
            score_windows=lambda m, v, w, d: [dict(x, score=0.9) for x in w], stride_for=lambda fps: 15),
        "speech.config": types.SimpleNamespace(WHISPER_DEVICE="cpu"),
    }
    for name, mod in fake.items():
        monkeypatch.setitem(sys.modules, name, mod)
    import fusion.run as run
    monkeypatch.setattr(run, "prepare_audio", lambda v, w: tmp_path / "a.wav")
    monkeypatch.setattr(run, "transcribe", lambda w, s, work: [])
    out = tmp_path / "out.json"
    monkeypatch.setattr(sys, "argv", ["run", "v.mp4", "--ckpt", "c.pt", "--out", str(out), *extra])
    run.main()
    return json.loads(out.read_text(encoding="utf-8")), calls


def test_main_defaults_to_shot_unit_and_saves_patches(monkeypatch, tmp_path):
    result, calls = _run_main(monkeypatch, tmp_path, [])
    assert calls == {"shot": 1, "whole": 0}
    assert result["audio_patches"] and result["audio_short_shots"] == ["S0009"]
    assert result["settings"]["audio_unit"] == "shot" and result["settings"]["audio_threshold"] == 0.3


def test_main_whole_unit_option(monkeypatch, tmp_path):
    result, calls = _run_main(monkeypatch, tmp_path, ["--audio-unit", "whole"])
    assert calls == {"shot": 0, "whole": 1} and result["settings"]["audio_unit"] == "whole"


def test_class_map_keeps_names_that_contain_commas():
    from audio_events.yamnet import class_names
    text = 'index,mid,display_name\n0,/m/09x0r,Speech\n1,/m/x,"Thump, thud"\n2,/m/y,"Inside, small room"\n'
    assert class_names(text) == ["Speech", "Thump, thud", "Inside, small room"]


def test_patch_label_is_best_target_class_even_when_speech_dominates():
    from audio_events.yamnet import TARGET_CLASSES, patches_from_scores
    assert TARGET_CLASSES == ("Shout", "Yell", "Screaming", "Slap, smack", "Slam")
    names = ["Speech", "Shout", "Slap, smack", "Music"]
    ps = patches_from_scores([[0.95, 0.05, 0.2, 0.9]], names, 960)
    assert (ps[0]["label"], ps[0]["score"]) == ("Slap, smack", 0.2)  # Speech·Music은 후보가 아니다


def test_patches_need_at_least_one_target_class():
    from audio_events.yamnet import patches_from_scores
    with pytest.raises(ValueError):
        patches_from_scores([[0.9, 0.1]], ["Speech", "Music"], 960)


def test_yamnet_scores_convert_only_target_class_columns(tmp_path, monkeypatch):
    import numpy as np
    from audio_events import yamnet

    class FakeTensor:
        def __init__(self, values):
            self.values = values

        def __getitem__(self, key):
            return FakeTensor(self.values[key])

        def numpy(self):
            return self.values

    class FakeModel:
        def __call__(self, samples):
            return FakeTensor(np.array([[0.9, 0.2, 0.5, 0.99, 0.1, 0.7, 0.4]])), None, None

        def class_map_path(self):
            return FakeTensor(str(class_map))

    class_map = tmp_path / "classes.csv"
    class_map.write_text(
        'index,mid,display_name\n'
        '0,/m/speech,Speech\n'
        '1,/m/slam,Slam\n'
        '2,/m/shout,Shout\n'
        '3,/m/music,Music\n'
        '4,/m/yell,Yell\n'
        '5,/m/scream,Screaming\n'
        '6,/m/slap,"Slap, smack"\n',
        encoding="utf-8",
    )
    monkeypatch.setattr(yamnet, "_load", lambda: FakeModel())

    scores, names = yamnet._scores(np.zeros(1, dtype=np.float32))

    assert names == ["Slam", "Shout", "Yell", "Screaming", "Slap, smack"]
    assert scores == [[0.2, 0.5, 0.1, 0.7, 0.4]]


def test_ablation_audio_threshold_changes_support():
    low = ablate(RESULT, LABELS, audio_threshold=0.1)["with_yamnet"]["review_rows"]
    high = ablate(RESULT, LABELS, audio_threshold=0.9)["with_yamnet"]["review_rows"]
    assert (low, high) == (4, 2)  # 0.8 패치가 임계값 0.9에서 모두 탈락


def test_skip_audio_option_disables_yamnet(monkeypatch, tmp_path):
    result, calls = _run_main(monkeypatch, tmp_path, ["--skip-audio"])
    assert calls == {"shot": 0, "whole": 0}
    assert result["events"] == [] and result["audio_patches"] == []  # 게이트: 음향 미실행은 제시하지 않음
    assert {e["evidence_status"] for e in result["suppressed_events"]} == {"audio_not_run"}


def _clip(shot_end, score, patch_ms):
    return {"shots": [{"shot_id": "S0001", "start_ms": 0, "end_ms": shot_end}],
            "windows": [win("S0001", 0, shot_end, score)],
            "audio_patches": [patch(*patch_ms)] if patch_ms else [], "settings": {"threshold": 0.5}}


def test_pool_shifts_clips_so_patches_never_cross_clips():
    from fusion.ablation import pool
    results = {"K001": _clip(2000, 0.9, (0, 960)), "K002": _clip(2000, 0.9, None)}
    labels = {"K001": {"S0001": True}, "K002": {"S0001": True}}
    merged, merged_labels = pool(results, labels)
    assert [s["shot_id"] for s in merged["shots"]] == ["K001/S0001", "K002/S0001"]
    assert merged["shots"][1]["start_ms"] >= merged["shots"][0]["end_ms"]
    assert merged_labels == {"K001/S0001": True, "K002/S0001": True}
    w = ablate(merged, merged_labels)["with_yamnet"]
    assert w["supported_rate_violent"] == 0.5  # K001만 소리가 뒷받침한다


def test_evaluate_dirs_pools_matching_files(tmp_path):
    from fusion.ablation import evaluate_dirs
    (tmp_path / "res").mkdir()
    (tmp_path / "lab").mkdir()
    for cid, patch_ms in (("K001", (0, 960)), ("K002", None)):
        (tmp_path / "res" / f"{cid}.json").write_text(json.dumps(_clip(2000, 0.9, patch_ms)), encoding="utf-8")
        (tmp_path / "lab" / f"{cid}.json").write_text(json.dumps({"S0001": True}), encoding="utf-8")
    assert evaluate_dirs(tmp_path / "res", tmp_path / "lab")["with_yamnet"]["supported_rate_violent"] == 0.5


def _write_clip(tmp_path, cid, shot_ids, labels_ids=None, shot_end=2000):
    (tmp_path / "res").mkdir(exist_ok=True)
    (tmp_path / "lab").mkdir(exist_ok=True)
    result = {"shots": [{"shot_id": i, "start_ms": n * shot_end, "end_ms": (n + 1) * shot_end} for n, i in enumerate(shot_ids)],
              "windows": [win(i, n * shot_end, (n + 1) * shot_end, 0.9) for n, i in enumerate(shot_ids)],
              "audio_patches": [], "settings": {"threshold": 0.5}}
    (tmp_path / "res" / f"{cid}.json").write_text(json.dumps(result), encoding="utf-8")
    (tmp_path / "lab" / f"{cid}.json").write_text(json.dumps({i: True for i in (labels_ids or shot_ids)}), encoding="utf-8")


def test_evaluate_dirs_skips_clip_whose_shots_do_not_match_labels(tmp_path):
    from fusion.ablation import evaluate_dirs
    _write_clip(tmp_path, "K001", ["S0001"])
    _write_clip(tmp_path, "K002", ["S0001", "S0002"], labels_ids=["S0001"])  # 서버가 숏을 하나 더 나눈 경우
    out = evaluate_dirs(tmp_path / "res", tmp_path / "lab")
    assert out["clips"] == 1 and out["skipped_clips"] == [{"clip": "K002", "reason": "숏 ID 불일치"}]


def test_evaluate_dirs_skips_clip_when_shot_times_differ_from_reference(tmp_path):
    from fusion.ablation import evaluate_dirs
    _write_clip(tmp_path, "K001", ["S0001"])
    _write_clip(tmp_path, "K002", ["S0001"])
    ref = {"K001": [{"shot_id": "S0001", "start_ms": 0, "end_ms": 2000}],
           "K002": [{"shot_id": "S0001", "start_ms": 0, "end_ms": 1500}]}  # 라벨링 때와 구간이 다르다
    out = evaluate_dirs(tmp_path / "res", tmp_path / "lab", reference_shots=ref)
    assert out["clips"] == 1 and out["skipped_clips"][0]["clip"] == "K002" and "구간" in out["skipped_clips"][0]["reason"]


def test_evaluate_dirs_fails_when_every_clip_is_skipped(tmp_path):
    from fusion.ablation import evaluate_dirs
    _write_clip(tmp_path, "K001", ["S0001", "S0002"], labels_ids=["S0001"])
    with pytest.raises(ValueError):
        evaluate_dirs(tmp_path / "res", tmp_path / "lab")


def test_sweep_dirs_returns_one_entry_per_audio_threshold(tmp_path):
    from fusion.ablation import sweep_dirs
    _write_clip(tmp_path, "K001", ["S0001"])
    out = sweep_dirs(tmp_path / "res", tmp_path / "lab", [0.1, 0.5])
    assert [o["audio_threshold"] for o in out] == [0.1, 0.5] and all(o["candidates_unchanged"] for o in out)


def test_batch_stops_at_first_failure_unless_keep_going(monkeypatch, tmp_path):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
    import run_eval_batch
    (tmp_path / "manifest.json").write_text(json.dumps([{"clip_id": "K001", "file": "videos/K001.mp4"}, {"clip_id": "K002", "file": "videos/K002.mp4"}]), encoding="utf-8")
    calls = []
    monkeypatch.setattr(run_eval_batch.subprocess, "run", lambda cmd: calls.append(cmd) or types.SimpleNamespace(returncode=1))
    monkeypatch.setattr(sys, "argv", ["b", "--data", str(tmp_path), "--ckpt", "c.pt", "--out", str(tmp_path / "o")])
    with pytest.raises(SystemExit) as e:
        run_eval_batch.main()
    assert "K001" in str(e.value.code) and len(calls) == 1  # 문자열 종료 메시지는 종료 코드 1로 나간다
    calls.clear()
    monkeypatch.setattr(sys, "argv", ["b", "--data", str(tmp_path), "--ckpt", "c.pt", "--out", str(tmp_path / "o2"), "--keep-going"])
    run_eval_batch.main()
    assert len(calls) == 4  # 클립 2개 × 버전 2개


def test_gated_metrics_count_only_audio_supported():
    r = ablate(RESULT, LABELS)  # S1(폭력)만 영상+음향 모두 적중, S2는 오탐이지만 소리가 없어 걸러진다
    g = r["with_yamnet"]
    assert (g["gated_rows"], g["gated_precision"], g["gated_recall"]) == (1, 1.0, 0.5)
    assert r["visual_only"]["gated_rows"] is None  # 음향 미실행이면 게이트 지표는 미정의
