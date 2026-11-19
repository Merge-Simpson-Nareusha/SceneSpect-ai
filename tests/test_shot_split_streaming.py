import numpy as np
import torch

from shot_split import detector


def test_streaming_detects_changes_across_batch_boundary(tmp_path, monkeypatch):
    class Capture:
        def __init__(self):
            self.index = 0
            self.frames = [np.full((4, 4, 3), i, dtype=np.uint8) for i in range(18)]

        def isOpened(self):
            return True

        def get(self, prop):
            if prop == detector.cv2.CAP_PROP_FPS:
                return 5.0
            if prop == detector.cv2.CAP_PROP_FRAME_COUNT:
                return len(self.frames)
            return 0

        def read(self):
            if self.index == len(self.frames):
                return False, None
            frame = self.frames[self.index]
            self.index += 1
            return True, frame

        def release(self):
            pass

    class Processor:
        def __call__(self, images, return_tensors):
            pixels = torch.tensor([np.asarray(image)[0, 0, 0] for image in images])
            return {"pixel_values": pixels[:, None, None, None]}

    class Model:
        def eval(self):
            return self

        def get_image_features(self, pixel_values):
            value = pixel_values[:, 0, 0, 0].float()
            return torch.stack((value, torch.ones_like(value)), dim=1)

    monkeypatch.setattr(detector.cv2, "VideoCapture", lambda _: Capture())
    monkeypatch.setattr(detector, "get_histogram", lambda frame: np.array([frame[0, 0, 0], 1], np.float32))
    monkeypatch.setattr(detector.cv2, "compareHist", lambda *args: 0.5)
    monkeypatch.setattr(detector, "CLIP_SIMILARITY_THRESHOLD", 1.1)
    monkeypatch.setattr(detector, "HISTOGRAM_MIN_DISTANCE", 0.2)
    monkeypatch.setattr(detector, "HISTOGRAM_DISTANCE_THRESHOLD", 1.1)

    candidates, duration, fps = detector.detect_video_changes(
        tmp_path / "synthetic.mp4", Model(), Processor(), "cpu"
    )

    assert (duration, fps) == (3.6, 5.0)
    assert len(candidates) == 17
    assert candidates[0] == {
        "timestamp": 0.2,
        "previous_timestamp": 0.0,
        "cosine_similarity": 0.7071,
        "histogram_distance": 0.5,
        "change_score": 0.3757,
    }
    assert candidates[-1]["timestamp"] == 3.4
