"""YOLO26 pose + BoT-SORT로 클립에서 프레임별 keypoint 추출. ultralytics는 사용 시점에 import."""
import cv2


def extract_frames(video_path, model_path, target_fps=10.0, device=None):
    """반환: (frames, dt). frames = [{track_id: (17,3) ndarray}]"""
    from ultralytics import YOLO

    cap = cv2.VideoCapture(str(video_path))
    # ASSUMPTION: fps 메타데이터가 없으면 target_fps로 가정해 stride=1이 된다(기록 없이 가정).
    fps = cap.get(cv2.CAP_PROP_FPS) or target_fps
    cap.release()
    # WHY: 분석 fps를 10(Δt=0.1s)로 낮추려고 vid_stride를 쓴다. 반환 dt = stride/fps.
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
