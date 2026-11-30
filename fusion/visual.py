"""숏 내부 윈도우별 R(2+1)D-18 violent 점수. torch/cv2는 호출 시점에 import."""


def load_model(ckpt_path, device, backend="onnx-static-pc", onnx_path=None):
    if backend == "onnx-static-pc":
        if onnx_path is None:
            raise ValueError("onnx_path is required for onnx-static-pc")
        import onnxruntime as ort

        return ort.InferenceSession(str(onnx_path), providers=["CPUExecutionProvider"])
    if backend != "torch":
        raise ValueError(f"unsupported video backend: {backend}")
    if ckpt_path is None:
        raise ValueError("ckpt_path is required for torch")

    import torch
    from r2plus1d_training.model import build_model

    model = build_model(pretrained=False)
    state = torch.load(ckpt_path, map_location=device)
    model.load_state_dict(state["model"] if "model" in state else state)
    return model.to(device).eval()


CLIP_LEN = 16  # 체크포인트가 16장 입력으로 학습됨
TRAIN_STRIDE_SEC = 149 / 15 / 30  # 학습 클립(150프레임, 30fps)에서 16장을 뽑은 간격(초)


def stride_for(fps):
    return max(1, round(fps * TRAIN_STRIDE_SEC))


def shot_frame_range(start_ms, end_ms, fps, frame_count):
    """숏 구간 → 메타데이터 프레임 범위 [first, last] (frame_count 안으로 제한)."""
    first = min(int(start_ms / 1000 * fps), frame_count - 1)
    last = max(first, min(int(end_ms / 1000 * fps) - 1, frame_count - 1))
    return first, last


def sample_windows(first, last, stride):
    """16장짜리 서브클립 인덱스 목록. 폭 이하 숏은 균등 추출 1개, 초과 숏은 stride 간격으로 이어 붙인다."""
    span = (CLIP_LEN - 1) * stride
    if last - first <= span:
        step = (last - first) / (CLIP_LEN - 1)
        return [[int(first + i * step) for i in range(CLIP_LEN)]]
    starts = list(range(first, last - span + 1, CLIP_LEN * stride))
    if starts[-1] + span < last:
        starts.append(last - span)  # 마지막은 숏 끝에 맞춘다 (앞 서브클립과 겹칠 수 있음)
    return [[s + i * stride for i in range(CLIP_LEN)] for s in starts]


def probe_video(video_path):
    """메타데이터의 fps·frame_count. 없으면 가정하지 않고 중단한다."""
    import cv2

    cap = cv2.VideoCapture(str(video_path))
    try:
        fps, frame_count = cap.get(cv2.CAP_PROP_FPS), int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    finally:
        cap.release()
    if not fps or fps <= 0 or frame_count <= 0:
        raise ValueError(f"메타데이터 없음: fps={fps}, frame_count={frame_count}")
    return {"fps": fps, "frame_count": frame_count}


def _read_frames(cap, indices):
    """지정 프레임을 읽어 RGB uint8 THWC로 반환. 하나라도 못 읽으면 None."""
    import cv2
    import numpy as np
    import torch

    frames = []
    for idx in indices:
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(idx))
        ok, bgr = cap.read()
        if not ok:
            return None
        frames.append(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB))
    return torch.from_numpy(np.stack(frames))


def score_windows(model, video_path, windows, device):
    """windows에 score를 채워 반환. 서브클립 최댓값이 숏 점수이고 디코딩 실패 숏은 score=None."""
    import cv2
    import torch
    from r2plus1d_training.video import preprocess_video

    meta = probe_video(video_path)
    fps, stride = meta["fps"], stride_for(meta["fps"])
    cap = cv2.VideoCapture(str(video_path))
    out = []
    try:
        for w in windows:
            first, last = shot_frame_range(w["start_ms"], w["end_ms"], fps, meta["frame_count"])
            scores = []
            for idx in sample_windows(first, last, stride):
                frames = _read_frames(cap, idx)
                if frames is None:
                    scores = None  # 서브클립 하나라도 디코딩 실패 → 숏 전체 실패
                    break
                clip = preprocess_video(frames).unsqueeze(0).to(device)
                with torch.no_grad():
                    if hasattr(model, "run"):
                        inputs = {model.get_inputs()[0].name: clip.cpu().numpy()}
                        logits = torch.from_numpy(model.run(None, inputs)[0])
                    else:
                        logits = model(clip)
                    scores.append(round(torch.softmax(logits, dim=1)[0, 1].item(), 4))  # labels: non_violent, violent
            if scores is None:
                out.append({**w, "score": None})
            else:  # 숏 점수 = 서브클립 최댓값
                out.append({**w, "score": max(scores), "subclip_scores": scores})
    finally:
        cap.release()
    return out
