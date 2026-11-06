"""YAMNet: 16 kHz 모노 wav → 0.96 s 패치(홉 0.48 s)별 top-1 클래스 구간 목록."""
from importlib.util import find_spec

SAMPLE_RATE = 16000  # CONTRACT: 입력은 16 kHz 모노. extract_audio 산출물과 같다.
PATCH_MS = 960
HOP_MS = 480
MODEL_URL = "https://tfhub.dev/google/yamnet/1"

# WHY: 의존성이 없으면 False. fusion이 audio_not_run으로 기록하게 하려는 것이다.
AVAILABLE = find_spec("tensorflow") is not None and find_spec("tensorflow_hub") is not None

_model = None


def _load():
    global _model
    if _model is None:
        import tensorflow as tf
        import tensorflow_hub as hub

        # CONSTRAINT: GPU는 torch 모델이 쓴다. TF가 VRAM을 선점하지 않도록 CPU로 고정한다.
        tf.config.set_visible_devices([], "GPU")
        _model = hub.load(MODEL_URL)
    return _model


def patches_from_scores(scores, class_names, duration_ms):
    """scores[N][521] → 패치 목록. 마지막 패치는 오디오 길이로 자른다."""
    patches = []
    for i, row in enumerate(scores):
        top = max(range(len(row)), key=row.__getitem__)
        start = i * HOP_MS  # CONTRACT: 시각 단위는 ms 정수. wav 0초 = 영상 0초.
        patches.append({"start_ms": start, "end_ms": min(start + PATCH_MS, duration_ms),
                        "label": class_names[top], "score": float(row[top])})
    return [p for p in patches if p["end_ms"] > p["start_ms"]]


def run(wav_path):
    """wav 한 개를 YAMNet에 넣어 패치 목록을 반환한다. 필터링은 하지 않는다."""
    import soundfile as sf

    audio, rate = sf.read(wav_path, dtype="float32")
    if rate != SAMPLE_RATE or audio.ndim != 1:
        raise ValueError(f"16 kHz 모노 wav만 받는다: rate={rate}, shape={audio.shape}")
    model = _load()
    scores, _, _ = model(audio)
    with open(model.class_map_path().numpy()) as f:
        names = [line.split(",")[2].strip().strip('"') for line in list(f)[1:]]
    return patches_from_scores(scores.numpy().tolist(), names, round(len(audio) * 1000 / rate))
