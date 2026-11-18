"""YAMNet: 16 kHz 모노 wav → 0.96 s 패치(홉 0.48 s)별 top-1 클래스 구간 목록."""
from importlib.util import find_spec

SAMPLE_RATE = 16000  # CONTRACT: 입력은 16 kHz 모노. extract_audio 산출물과 같다.
PATCH_MS = 960
HOP_MS = 480
MODEL_URL = "https://tfhub.dev/google/yamnet/1"
# CONTRACT: 음향 근거로 쓰는 AudioSet 클래스 5개. 사용자 확정. AudioSet에는 Punch가 없고 Slap은 "Slap, smack"이다.
TARGET_CLASSES = ("Shout", "Yell", "Screaming", "Slap, smack", "Slam")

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
    """scores[N][521] → 패치 목록. label·score는 TARGET_CLASSES 중 최고 클래스이며 Speech 등은 보지 않는다."""
    targets = [i for i, n in enumerate(class_names) if n in TARGET_CLASSES]
    if not targets:
        raise ValueError("TARGET_CLASSES가 클래스 목록에 없다")
    patches = []
    for i, row in enumerate(scores):
        top = max(targets, key=row.__getitem__)
        start = i * HOP_MS  # CONTRACT: 시각 단위는 ms 정수. wav 0초 = 영상 0초.
        patches.append({"start_ms": start, "end_ms": min(start + PATCH_MS, duration_ms),
                        "label": class_names[top], "score": float(row[top])})
    return [p for p in patches if p["end_ms"] > p["start_ms"]]


def class_names(text):
    """class_map.csv 본문 → 클래스 이름. 이름에 쉼표가 있어(\"Thump, thud\") csv로 읽는다."""
    import csv
    import io

    return [row[2] for row in list(csv.reader(io.StringIO(text)))[1:]]


def _scores(samples):
    """모델 추론 한 번. (패치별 521 클래스 확률, 클래스 이름)을 반환한다."""
    model = _load()
    scores, _, _ = model(samples)
    with open(model.class_map_path().numpy()) as f:
        names = class_names(f.read())
    target_indices = [i for i, name in enumerate(names) if name in TARGET_CLASSES]
    if not target_indices:
        raise ValueError("TARGET_CLASSES가 클래스 목록에 없다")
    target_names = [names[i] for i in target_indices]
    return scores[:, target_indices].numpy().tolist(), target_names


def _read(wav_path):
    import soundfile as sf

    audio, rate = sf.read(wav_path, dtype="float32")
    if rate != SAMPLE_RATE or audio.ndim != 1:
        raise ValueError(f"16 kHz 모노 wav만 받는다: rate={rate}, shape={audio.shape}")
    return audio, rate


def run(wav_path):
    """wav 전체를 한 번에 넣어 패치 목록을 반환한다. 컷과 무관한 격자라 패치가 컷에 걸칠 수 있다."""
    audio, rate = _read(wav_path)
    scores, names = _scores(audio)
    return patches_from_scores(scores, names, round(len(audio) * 1000 / rate))


def patches_by_shot(audio, rate, shots):
    """숏 구간으로 자른 오디오를 숏마다 추론한다. 패치는 숏 밖으로 나가지 않는다. (패치, 건너뛴 숏 id) 반환."""
    patches, short = [], []
    for shot in shots:
        samples = audio[round(shot["start_ms"] * rate / 1000):round(shot["end_ms"] * rate / 1000)]
        # WHY: 0.96 s 미만 숏은 패딩 점수를 만들지 않고 건너뛴다. 결정 대기(A 패딩 / B 건너뜀)의 B안 기본값.
        if len(samples) * 1000 / rate < PATCH_MS:
            short.append(shot["shot_id"])
            continue
        scores, names = _scores(samples)
        for p in patches_from_scores(scores, names, shot["end_ms"] - shot["start_ms"]):
            if p["end_ms"] - p["start_ms"] == PATCH_MS:  # 자투리 패딩 패치 제외
                patches.append({**p, "start_ms": p["start_ms"] + shot["start_ms"],
                                "end_ms": p["end_ms"] + shot["start_ms"]})
    return patches, short


def run_shots(wav_path, shots):
    """wav를 읽어 숏 단위로 패치를 만든다."""
    audio, rate = _read(wav_path)
    return patches_by_shot(audio, rate, shots)
