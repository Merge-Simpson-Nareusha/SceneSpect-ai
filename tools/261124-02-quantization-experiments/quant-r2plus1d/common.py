"""W3 공통: fusion.visual을 호출만 한다(수정 없음). 저장소 루트를 sys.path에 추가."""
import os, sys, hashlib
os.environ.setdefault("OMP_NUM_THREADS", "2"); os.environ.setdefault("MKL_NUM_THREADS", "2")
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../.."))
sys.path.insert(0, ROOT)
CKPT = f"{ROOT}/gpu-bundle/multimodal-fusion/models/r2plus1d18/best_randomsplit.pt"
VIDEO = f"{ROOT}/data/261124-01-cpu-1gb/pilot-5min.mp4"
BASE = f"{ROOT}/docs/reports/261124-02-pilot-5min/result.json"
MODELS = f"{ROOT}/runs/quantization/r2plus1d"
OUT = f"{ROOT}/docs/reports/261124-11-quantization-experiments/accuracy/r2plus1d"

def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()

def official_windows():
    """fusion.visual 규칙 그대로 pilot-5min 단일 숏(0~300033ms)의 서브클립 인덱스."""
    from fusion import visual as v
    m = v.probe_video(VIDEO); fps = m["fps"]
    f, l = v.shot_frame_range(0, 300033, fps, m["frame_count"])
    return v.sample_windows(f, l, v.stride_for(fps)), m

def dense_windows():
    """공식 서브클립을 포함하는 10프레임 간격 슬라이딩 윈도(약 900개)."""
    from fusion import visual as v
    m = v.probe_video(VIDEO); st = v.stride_for(m["fps"]); span = 15 * st
    f, l = v.shot_frame_range(0, 300033, m["fps"], m["frame_count"])
    return [[s + i * st for i in range(16)] for s in range(f, l - span + 1, 10)]

def clips(windows):
    """윈도별 전처리 텐서(1,3,16,112,112)를 하나씩 낸다. fusion.visual과 동일 함수 사용."""
    import cv2
    from fusion import visual as v
    from r2plus1d_training.video import preprocess_video
    cap = cv2.VideoCapture(VIDEO)
    try:
        for idx in windows:
            fr = v._read_frames(cap, idx)
            yield preprocess_video(fr).unsqueeze(0)
    finally:
        cap.release()
