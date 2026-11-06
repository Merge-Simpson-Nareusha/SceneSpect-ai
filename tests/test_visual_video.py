"""#12 회귀: probe_video·score_windows가 실제 영상(합성 mp4)에서 동작한다."""
import pytest

cv2 = pytest.importorskip("cv2")
np = pytest.importorskip("numpy")
torch = pytest.importorskip("torch")

from fusion.visual import probe_video, score_windows


@pytest.fixture()
def video(tmp_path):
    path = tmp_path / "t.mp4"
    w = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 30, (64, 64))
    for i in range(90):
        w.write(np.full((64, 64, 3), i * 2, np.uint8))
    w.release()
    return path


class Fixed(torch.nn.Module):
    def forward(self, x):
        return torch.tensor([[0.0, 1.0]])


def test_probe_video_reads_fps_and_frame_count(video):
    meta = probe_video(video)
    assert meta["fps"] == 30.0 and meta["frame_count"] == 90


def test_probe_video_stops_when_metadata_missing(tmp_path):
    (tmp_path / "bad.mp4").write_bytes(b"not a video")
    with pytest.raises(ValueError):
        probe_video(tmp_path / "bad.mp4")


def test_score_windows_returns_score_per_shot(video):
    ws = [{"shot_id": "S1", "start_ms": 0, "end_ms": 2000}, {"shot_id": "S2", "start_ms": 2000, "end_ms": 3000}]
    out = score_windows(Fixed(), video, ws, "cpu")
    assert [o["shot_id"] for o in out] == ["S1", "S2"]
    assert all(o["score"] == 0.7311 and o["subclip_scores"] == [0.7311] for o in out)
