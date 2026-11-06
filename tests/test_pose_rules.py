import numpy as np

from pose_rules.classify import predict, score_clip
from pose_rules.evaluate import metrics

DT = 0.1


def person(cx, wrist=None, ankle=None, hip_dx=0.0):
    """cx 중심 인물. 어깨 폭 40, 골반 y=120."""
    kp = np.zeros((17, 3))
    kp[0] = (cx, 20, 1)
    kp[5], kp[6] = (cx - 20, 50, 1), (cx + 20, 50, 1)
    kp[11], kp[12] = (cx - 15 + hip_dx, 120, 1), (cx + 15 + hip_dx, 120, 1)
    if wrist is not None:
        kp[10] = (*wrist, 1)
    if ankle is not None:
        kp[16] = (*ankle, 1)
    return kp


def test_punch_scores_violent():
    # A(cx=-100)의 손목이 B(cx=100) 왼 어깨(80,50)로 접근 → 접촉 → B 골반이 밀려남
    wx = [-60, -20, 20, 60, 60, 60, 60]
    hip = [0, 0, 0, 0, 10, 20, 30]
    frames = [{1: person(-100, wrist=(x, 50)), 2: person(100, hip_dx=h)} for x, h in zip(wx, hip)]
    score, parts = score_clip(frames, DT)
    assert parts["punch"] >= 1 and predict(score) == 1


def test_kick_scores_violent():
    ay = [260, 200, 140, 80, 60, 60, 60]
    hip = [0, 0, 0, 0, 10, 20, 30]
    frames = [{1: person(-100, ankle=(80, y)), 2: person(100, hip_dx=h)} for y, h in zip(ay, hip)]
    assert score_clip(frames, DT)[1]["kick"] >= 1


def test_push_scores_violent():
    # 손목이 계속 붙어 있고 B 골반이 A→B 방향(+x)으로 15px 이동
    frames = [{1: person(-100, wrist=(70, 50)), 2: person(100, hip_dx=h)} for h in (0, 8, 16, 24, 32)]
    assert score_clip(frames, DT)[1]["push"] >= 1


def test_far_and_static_is_non_violent():
    frames = [{1: person(-300, wrist=(-250, 50)), 2: person(100)} for _ in range(8)]
    score, _ = score_clip(frames, DT)
    assert predict(score) == 0


def test_single_person_or_missing_keypoints_scores_zero():
    assert score_clip([{1: person(0)}] * 5, DT)[0] == 0
    assert score_clip([{}] * 5, DT)[0] == 0


def test_metrics():
    m = metrics([1, 1, 0, 0], [2.0, 0.4, 0.2, 1.5])
    assert m["confusion_matrix"] == {"tp": 1, "fp": 1, "fn": 1, "tn": 1}
    assert m["accuracy"] == 0.5 and m["roc_auc"] == 0.75


def test_sweep_picks_config_that_separates_classes():
    from pose_rules.config import Config
    from pose_rules.tune import sweep

    wx = [-60, -20, 20, 60, 60, 60, 60]
    hip = [0, 0, 0, 0, 10, 20, 30]
    hit = [{1: person(-100, wrist=(x, 50)), 2: person(100, hip_dx=h)} for x, h in zip(wx, hip)]
    miss = [{1: person(-300, wrist=(-250, 50)), 2: person(100)} for _ in range(7)]
    ranked = sweep([(1, hit, DT), (0, miss, DT)], Config(), {"theta_d": (0.6,)})
    assert ranked[0][0] == 1.0


def test_pipeline_runs_end_to_end_and_blocks_second_test_run(tmp_path, monkeypatch):
    import json

    import pytest

    from pose_rules import cache, pipeline

    rows = []
    for split in ("train", "test"):
        for label in (0, 1):
            cid = f"{split}{label}"
            (tmp_path / "clips").mkdir(exist_ok=True)
            (tmp_path / "clips" / f"{cid}.mp4").write_bytes(b"")
            rows.append({"clip_id": cid, "split": split, "label": label, "file_path": f"clips/{cid}.mp4"})
    (tmp_path / "manifests").mkdir()
    (tmp_path / "manifests" / "manifest.jsonl").write_text("\n".join(json.dumps(r) for r in rows))

    wx = [-60, -20, 20, 60, 60, 60, 60]
    hit = [{1: person(-100, wrist=(x, 50)), 2: person(100, hip_dx=h)} for x, h in zip(wx, [0, 0, 0, 0, 10, 20, 30])]
    miss = [{1: person(-300, wrist=(-250, 50)), 2: person(100)} for _ in range(7)]
    monkeypatch.setattr(cache, "extract_frames", lambda path, *a: (hit if path.stem.endswith("1") else miss, DT))
    monkeypatch.setattr(pipeline, "limit_gpu", lambda *a: None)

    _, tested = pipeline.run(tmp_path, "m.pt", tmp_path / "out")
    assert tested["metrics"]["accuracy"] == 1.0 and (tmp_path / "out" / "REPORT.md").exists()
    with pytest.raises(FileExistsError):
        pipeline.run(tmp_path, "m.pt", tmp_path / "out")


def test_check_dataset_reports_missing_class(tmp_path):
    import json

    import pytest

    from pose_rules.pipeline import check_dataset

    (tmp_path / "manifests").mkdir()
    (tmp_path / "manifests" / "manifest.jsonl").write_text(json.dumps({"split": "train", "label": 0, "file_path": "x.mp4"}))
    with pytest.raises(ValueError, match="폭력/비폭력"):
        check_dataset(tmp_path)


def test_tuned_rwf2000_preset_keeps_defaults_unchanged():
    from pose_rules.config import TUNED_RWF2000, Config

    assert (Config().theta_d, Config().theta_r, Config().theta_p) == (0.6, 0.8, 0.3)
    t = TUNED_RWF2000
    assert (t.theta_d, t.theta_v, t.theta_r, t.theta_p, t.tau) == (0.9, 1.5, 0.5, 0.2, 1.0)
