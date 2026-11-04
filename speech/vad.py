"""faster-whisper에 포함된 Silero VAD로 음성 구간을 검출함"""

import time

from .config import VAD_OPTIONS
from .utils import format_timestamp, save_json


def get_vad_parameters():
    """VAD 설정값 범위를 검사하고 복사본을 반환함"""
    parameters = dict(VAD_OPTIONS)
    if not 0 < parameters["threshold"] < 1:
        raise ValueError("VAD threshold는 0과 1 사이여야 함")
    for name in ("min_speech_duration_ms", "min_silence_duration_ms", "speech_pad_ms"):
        if parameters[name] < 0:
            raise ValueError(f"{name}은 0 이상이어야 함")
    return parameters


def get_whisper_vad_options(enabled):
    """전사 시 시간 복원은 faster-whisper 내장 VAD 경로에 맡김"""
    return {
        "vad_filter": enabled,
        "vad_parameters": get_vad_parameters() if enabled else None,
    }


def analyze_vad(audio, sample_rate, out_dir):
    """음성 구간을 찾아 vad.json에 기록함 (음성을 자르거나 이어 붙이지 않음)"""
    import numpy as np
    from faster_whisper.vad import VadOptions, get_speech_timestamps

    # CONSTRAINT: 내장 Silero VAD는 16kHz mono 입력만 받는다 (audio.py 변환 결과와 짝).
    if sample_rate != 16000:
        raise ValueError("VAD 입력은 16kHz mono 음성이어야 함")
    if audio.ndim != 1 or not np.isfinite(audio).all():
        raise ValueError("VAD 입력은 유한한 값으로 구성된 mono 음성이어야 함")
    begin = time.perf_counter()
    spans = get_speech_timestamps(
        audio, VadOptions(**get_vad_parameters()), sampling_rate=sample_rate
    )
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
        "spans_seconds": [
            {"start": s["start"] / sample_rate, "end": s["end"] / sample_rate}
            for s in spans
        ],
    }
    save_json(out_dir / "vad.json", data)
    print(f"VAD: {len(spans)}개 음성 구간, 음성 {speech_seconds:.3f}초", flush=True)
    for span in data["spans_seconds"]:
        print(
            f"  [{format_timestamp(span['start'])}–{format_timestamp(span['end'])}]",
            flush=True,
        )
    return data
