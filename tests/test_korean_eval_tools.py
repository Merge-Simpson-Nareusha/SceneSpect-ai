"""한국어 평가셋 수집·라벨 도구의 순수 로직 검증."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

from collect_korean_eval import is_usable, pick_window


def test_pick_window_short_source_uses_whole_clip():
    assert pick_window(40) == (0, 40)


def test_pick_window_long_source_takes_30s_from_30_percent():
    start, end = pick_window(600)
    assert (start, end) == (180, 210)


def test_pick_window_never_exceeds_duration():
    start, end = pick_window(50)
    assert end <= 50 and end - start == 30


CC = "Creative Commons Attribution license (reuse allowed)"


def info(**kw):
    return {"id": "a", "title": "몸싸움", "license": CC, "duration": 100, **kw}


def test_is_usable_requires_cc_korean_and_length():
    assert is_usable(info(), set())
    assert not is_usable(info(license="Standard YouTube License"), set())
    assert not is_usable(info(title="fight", language="en"), set())
    assert is_usable(info(title="fight", language="ko"), set())
    assert not is_usable(info(duration=10), set())
    assert not is_usable(info(is_live=True), set())
    assert not is_usable(info(), {"a"})


import json

import pytest
from label_server import apply_label, export_ablation, parse_range, save_label

SHOTS = {"K001": [{"shot_id": "S0001", "start_ms": 0, "end_ms": 1000}, {"shot_id": "S0002", "start_ms": 1000, "end_ms": 3000}]}


def test_apply_label_marks_human_and_keeps_other_shots():
    labels = {"K001": {"S0001": {"violent": False, "kind": "none", "source": "ai", "note": ""}}}
    out = apply_label(labels, SHOTS, "K001", "S0001", True, "fight_real", "주먹")
    assert out["K001"]["S0001"] == {"violent": True, "kind": "fight_real", "source": "human", "note": "주먹"}
    assert labels["K001"]["S0001"]["source"] == "ai"  # 원본은 바뀌지 않는다


@pytest.mark.parametrize("clip,shot,violent", [("K999", "S0001", True), ("K001", "S9999", True), ("K001", "S0001", "yes")])
def test_apply_label_rejects_unknown_ids_and_non_bool(clip, shot, violent):
    with pytest.raises(ValueError):
        apply_label({}, SHOTS, clip, shot, violent, "none", "")


def test_export_ablation_has_bool_per_shot_and_requires_all_shots():
    labels = {"K001": {"S0001": {"violent": True, "kind": "x", "source": "ai", "note": ""},
                       "S0002": {"violent": False, "kind": "none", "source": "ai", "note": ""}}}
    assert export_ablation(labels, SHOTS, "K001") == {"S0001": True, "S0002": False}
    del labels["K001"]["S0002"]
    with pytest.raises(ValueError):
        export_ablation(labels, SHOTS, "K001")


def test_save_label_writes_labels_and_per_clip_ablation_file(tmp_path):
    (tmp_path / "shots.json").write_text(json.dumps(SHOTS), encoding="utf-8")
    base = {"K001": {s["shot_id"]: {"violent": False, "kind": "none", "source": "ai", "note": ""} for s in SHOTS["K001"]}}
    (tmp_path / "labels.json").write_text(json.dumps(base), encoding="utf-8")
    save_label(tmp_path, {"clip_id": "K001", "shot_id": "S0002", "violent": True, "kind": "fight_real", "note": ""})
    saved = json.loads((tmp_path / "labels.json").read_text(encoding="utf-8"))
    assert saved["K001"]["S0002"]["source"] == "human" and saved["K001"]["S0001"]["source"] == "ai"
    assert json.loads((tmp_path / "labels" / "K001.json").read_text(encoding="utf-8")) == {"S0001": False, "S0002": True}


def test_parse_range():
    assert parse_range("bytes=0-99", 1000) == (0, 99)
    assert parse_range("bytes=900-", 1000) == (900, 999)
    assert parse_range("bytes=-100", 1000) == (900, 999)
    assert parse_range("bytes=0-5000", 1000) == (0, 999)
    assert parse_range(None, 1000) is None
    assert parse_range("bytes=2000-", 1000) is None


def test_is_usable_excludes_real_incidents_and_minors():
    for title in ("초등학생 주먹다짐", "고등학교 학폭 영상", "CCTV 폭행 사건", "손정민 영상 사건"):
        assert not is_usable(info(title=title), set())
    assert is_usable(info(title="영화 속 1대1 맨몸 격투씬"), set())


from build_ai_labels import build_labels, expand


def test_expand_ranges():
    assert expand("10-12,17") == {10, 11, 12, 17}
    assert expand("") == set()


def test_build_labels_defaults_false_and_marks_ai_source():
    shots = {"K001": [{"shot_id": f"S{i:04d}"} for i in (1, 2, 3, 4)]}
    ai = {"K001": {"true": "2", "kind": "action_staged", "unsure": "2,3", "sport": "4", "note": "영화"}}
    out = build_labels(shots, ai)["K001"]
    assert out["S0001"] == {"violent": False, "kind": "none", "source": "ai", "note": "영화"}
    assert out["S0002"] == {"violent": True, "kind": "action_staged", "source": "ai", "note": "[불확실] 영화"}
    assert out["S0003"]["note"].startswith("[불확실]") and out["S0003"]["violent"] is False
    assert out["S0004"]["kind"] == "combat_sport" and out["S0004"]["violent"] is True  # 사용자 결정: 격투 스포츠도 폭력


def test_build_labels_refuses_clip_nobody_looked_at():
    with pytest.raises(ValueError):
        build_labels({"K009": [{"shot_id": "S0001"}]}, {})


def test_export_all_writes_one_ablation_file_per_clip(tmp_path):
    from label_server import export_all
    (tmp_path / "shots.json").write_text(json.dumps(SHOTS), encoding="utf-8")
    labels = {"K001": {s["shot_id"]: {"violent": s["shot_id"] == "S0002", "kind": "none", "source": "ai", "note": ""} for s in SHOTS["K001"]}}
    (tmp_path / "labels.json").write_text(json.dumps(labels), encoding="utf-8")
    assert export_all(tmp_path) == ["K001"]
    assert json.loads((tmp_path / "labels" / "K001.json").read_text(encoding="utf-8")) == {"S0001": False, "S0002": True}


def _lab(v, src="ai", kind="action_staged"):
    return {"violent": v, "kind": kind if v else "none", "source": src, "note": "원본"}


def test_remap_splits_shot_and_keeps_label():
    from remap_labels import remap_clip
    old = [{"shot_id": "S0001", "start_ms": 0, "end_ms": 1000}, {"shot_id": "S0002", "start_ms": 1000, "end_ms": 3000}]
    new = [{"shot_id": "S0001", "start_ms": 0, "end_ms": 1000}, {"shot_id": "S0002", "start_ms": 1000, "end_ms": 2000}, {"shot_id": "S0003", "start_ms": 2000, "end_ms": 3000}]
    out = remap_clip(old, new, {"S0001": _lab(False), "S0002": _lab(True)})
    assert [out[k]["violent"] for k in ("S0001", "S0002", "S0003")] == [False, True, True]
    assert out["S0002"]["source"] == "ai-remap" and out["S0002"]["note"].startswith("[재대응]")


def test_remap_mixed_overlap_follows_longer_side_and_asks_for_check():
    from remap_labels import remap_clip
    old = [{"shot_id": "S0001", "start_ms": 0, "end_ms": 1000}, {"shot_id": "S0002", "start_ms": 1000, "end_ms": 4000}]
    new = [{"shot_id": "S0001", "start_ms": 0, "end_ms": 4000}]
    out = remap_clip(old, new, {"S0001": _lab(False), "S0002": _lab(True)})["S0001"]
    assert out["violent"] is True and out["note"].startswith("[재대응·확인필요]")


def test_remap_marks_human_label_for_recheck():
    from remap_labels import remap_clip
    old = [{"shot_id": "S0001", "start_ms": 0, "end_ms": 1000}]
    new = [{"shot_id": "S0001", "start_ms": 0, "end_ms": 1050}]
    assert remap_clip(old, new, {"S0001": _lab(True, src="human")})["S0001"]["source"] == "human-remap"


def test_remap_all_leaves_unchanged_clips_alone():
    from remap_labels import remap_all
    same = [{"shot_id": "S0001", "start_ms": 0, "end_ms": 1000}]
    moved_old = [{"shot_id": "S0001", "start_ms": 0, "end_ms": 2000}]
    moved_new = [{"shot_id": "S0001", "start_ms": 0, "end_ms": 1000}, {"shot_id": "S0002", "start_ms": 1000, "end_ms": 2000}]
    labels = {"A": {"S0001": _lab(True)}, "B": {"S0001": _lab(False)}}
    out, changed = remap_all({"A": same, "B": moved_old}, {"A": [{**same[0], "end_ms": 1050}], "B": moved_new}, labels)
    assert changed == ["B"] and out["A"] == labels["A"] and set(out["B"]) == {"S0001", "S0002"}
