"""Whisper Medium와 Whisper + Silero VAD 전사."""

import dataclasses
import gc
import time

from utils import format_timestamp, save_json
from vad import analyze_vad, get_whisper_vad_options
from transcript_export import export_transcript

from config import (
    CPU_THREADS,
    NAMES,
    OUT,
    RUN,
    START,
    WHISPER_COMPUTE_TYPE,
    WHISPER_DEVICE,
    WHISPER_MODEL_SIZE,
    WHISPER_OPTIONS,
    WORK,
)


def transcribe_whisper(keys=("A", "C")):
    """한 모델 인스턴스로 A(VAD 없음)와 C(Silero VAD)를 차례로 실행합니다."""
    import soundfile as sf
    from faster_whisper import WhisperModel

    audio, sr = sf.read(RUN / "audio.wav", dtype="float32")
    vad_data = analyze_vad(audio, sr)
    t = time.perf_counter()
    model = WhisperModel(
        WHISPER_MODEL_SIZE,
        device=WHISPER_DEVICE,
        compute_type=WHISPER_COMPUTE_TYPE,
        cpu_threads=CPU_THREADS,
        num_workers=1,
        download_root=str(WORK / "models"),
    )
    load = time.perf_counter() - t
    for key in keys:
        if key not in ("A", "C"):
            raise ValueError("Whisper 방식은 A 또는 C여야 합니다.")
        vad = key == "C"
        print(f"\n{key}. {NAMES[key]} 전사 시작...", flush=True)
        t = time.perf_counter()
        if vad and not vad_data["sample_spans"]:
            # 음성으로 감지된 구간이 없으면 생성 모델의 무음 환각을 피합니다.
            iterator, info = iter(()), None
        else:
            iterator, info = model.transcribe(
                audio,
                **get_whisper_vad_options(vad),
                **WHISPER_OPTIONS,
            )
        segments = []
        for segment in iterator:  # 실제 전사는 generator를 끝까지 순회할 때 완료됩니다.
            item = dataclasses.asdict(segment)
            segments.append(item)
            print(
                f"{key} [{format_timestamp(START + segment.start)} --> {format_timestamp(START + segment.end)}] {segment.text}",
                flush=True,
            )
        elapsed = time.perf_counter() - t
        result = dict(
            model=f"Systran/faster-whisper-{WHISPER_MODEL_SIZE}",
            device=WHISPER_DEVICE,
            compute_type=WHISPER_COMPUTE_TYPE,
            load_download_seconds=load,
            transcribe_seconds=elapsed,
            duration=len(audio) / sr,
            duration_after_vad=info.duration_after_vad if info else 0.0,
            text="".join(s["text"] for s in segments),
            segments=segments,
            options=WHISPER_OPTIONS,
            vad_filter=vad,
        )
        if vad:
            result["vad_options"] = vad_data["parameters"]
            result["vad_spans"] = vad_data["sample_spans"]
            result["vad_detection_seconds"] = vad_data["detection_seconds"]
        save_json(OUT / f"{key}.json", result)
        if vad:
            export_transcript(result)
        print(f"{key}. 전사 완료: {elapsed:.3f}초", flush=True)
    del model
    gc.collect()
