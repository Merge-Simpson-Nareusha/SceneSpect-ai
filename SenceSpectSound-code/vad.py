"""faster-whisper에 포함된 Silero VAD로 음성 구간을 검출합니다."""

import time

from config import OUT, RUN, START, VAD_OPTIONS
from utils import format_timestamp, save_json


def get_vad_parameters():
    """짧은 발화를 버리지 않고, 긴 문맥과 앞뒤 여유를 보존합니다."""
    parameters = dict(VAD_OPTIONS)
    if not 0 < parameters["threshold"] < 1:
        raise ValueError("VAD threshold는 0과 1 사이여야 합니다.")
    for name in ("min_speech_duration_ms", "min_silence_duration_ms", "speech_pad_ms"):
        if parameters[name] < 0:
            raise ValueError(f"{name}은 0 이상이어야 합니다.")
    return parameters


def get_whisper_vad_options(enabled):
    """실제 전사 시 시간 복원은 faster-whisper 내장 VAD 경로에 맡깁니다."""
    return {
        "vad_filter": enabled,
        "vad_parameters": get_vad_parameters() if enabled else None,
    }


def detect_speech_regions(audio, sample_rate=16000):
    """원본 샘플 기준 구간을 반환합니다. 음성을 이어 붙이거나 시간을 바꾸지 않습니다."""
    import numpy as np
    from faster_whisper.vad import VadOptions, get_speech_timestamps

    if sample_rate != 16000:
        raise ValueError("VAD 입력은 16kHz mono 음성이어야 합니다.")
    if audio.ndim != 1 or not np.isfinite(audio).all():
        raise ValueError("VAD 입력은 유한한 값으로 구성된 mono 음성이어야 합니다.")
    return get_speech_timestamps(
        audio,
        VadOptions(**get_vad_parameters()),
        sampling_rate=sample_rate,
    )


def analyze_vad(audio=None, sample_rate=None):
    """실제 음성 구간과 적용 설정을 vad.json에 기록합니다."""
    import soundfile as sf

    if audio is None:
        audio, sample_rate = sf.read(RUN / "audio.wav", dtype="float32")
    begin = time.perf_counter()
    spans = detect_speech_regions(audio, sample_rate)
    elapsed = time.perf_counter() - begin
    speech_seconds = sum(s["end"] - s["start"] for s in spans) / sample_rate
    data = {
        "model": "Silero VAD (faster-whisper bundled ONNX)",
        "sample_rate": sample_rate,
        "parameters": get_vad_parameters(),
        "duration_seconds": len(audio) / sample_rate,
        "speech_seconds": speech_seconds,
        "detection_seconds": elapsed,
        "sample_spans": spans,
        "video_spans": [
            {
                "start": START + s["start"] / sample_rate,
                "end": START + s["end"] / sample_rate,
            }
            for s in spans
        ],
    }
    save_json(OUT / "vad.json", data)
    print(f"VAD: {len(spans)}개 음성 구간, 음성 {speech_seconds:.3f}초", flush=True)
    for span in data["video_spans"]:
        print(
            f"  [{format_timestamp(span['start'])}–{format_timestamp(span['end'])}]",
            flush=True,
        )
    return data
