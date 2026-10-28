"""숏 내부 윈도우별 R(2+1)D-18 violent 점수. torch/cv2는 호출 시점에 import."""


def load_model(ckpt_path, device):
    import torch
    from r2plus1d_training.model import build_model

    model = build_model(pretrained=False)
    state = torch.load(ckpt_path, map_location=device)
    model.load_state_dict(state["model"] if "model" in state else state)
    return model.to(device).eval()


def _read_frames(cap, start_ms, end_ms, fps):
    """윈도우 안에서 16프레임을 균등 추출 (RGB uint8 THWC)."""
    import cv2
    import numpy as np
    import torch

    first = int(start_ms / 1000 * fps)
    last = max(first, int(end_ms / 1000 * fps) - 1)
    frames = []
    for idx in np.linspace(first, last, 16).astype(int):
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(idx))
        ok, bgr = cap.read()
        if ok:
            frames.append(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB))
    if not frames:
        return None
    return torch.from_numpy(np.stack(frames))


def score_windows(model, video_path, windows, device):
    """windows에 score를 채워 반환. 디코딩 실패 윈도우는 score=None으로 두고 제외한다."""
    import cv2
    import torch
    from r2plus1d_training.video import preprocess_video

    cap = cv2.VideoCapture(str(video_path))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    out = []
    try:
        for w in windows:
            frames = _read_frames(cap, w["start_ms"], w["end_ms"], fps)
            if frames is None:
                out.append({**w, "score": None})
                continue
            clip = preprocess_video(frames).unsqueeze(0).to(device)
            with torch.no_grad():
                score = torch.softmax(model(clip), dim=1)[0, 1].item()  # labels: non_violent, violent
            out.append({**w, "score": round(score, 4)})
    finally:
        cap.release()
    return out
