"""YOLO26 pose + BoT-SORT로 클립에서 프레임별 keypoint 추출. ultralytics는 사용 시점에 import."""
import cv2


def extract_frames(video_path, model_path, target_fps=10.0, device=None):
    """반환: (frames, dt). frames = [{track_id: (17,3) ndarray}]"""
    cap = cv2.VideoCapture(str(video_path))
    fps = cap.get(cv2.CAP_PROP_FPS)
    cap.release()
    if not fps or fps <= 0:  # 가정하지 않고 중단한다 (fusion/visual.py probe_video와 같은 규칙)
        raise ValueError(f"메타데이터 없음: fps={fps}, video={video_path}")
    from ultralytics import YOLO

    stride = max(1, round(fps / target_fps))
    model = YOLO(str(model_path))
    frames = []
    for r in model.track(
        source=str(video_path), stream=True, persist=True, tracker="botsort.yaml",
        vid_stride=stride, verbose=False, device=device,
    ):
        f = {}
        if r.boxes is not None and r.boxes.id is not None and r.keypoints is not None:
            for tid, kp in zip(r.boxes.id.int().tolist(), r.keypoints.data.cpu().numpy()):
                f[tid] = kp
        frames.append(f)
    return frames, stride / fps
