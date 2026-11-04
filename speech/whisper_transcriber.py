"""Whisper Medium(A)와 Whisper + Silero VAD(B) 전사"""

import dataclasses
import time

from .config import (
    CPU_THREADS,
    NAMES,
    WHISPER_COMPUTE_TYPE,
    WHISPER_DEVICE,
    WHISPER_MODEL_SIZE,
    WHISPER_OPTIONS,
    WORK,
)
from .transcript_export import export_transcript
from .utils import format_timestamp, save_json
from .vad import analyze_vad, get_whisper_vad_options


def load_model():
    """Whisper 모델을 한 번 불러옴 (여러 영상에서 재사용함)"""
    from faster_whisper import WhisperModel

    begin = time.perf_counter()
    model = WhisperModel(
        WHISPER_MODEL_SIZE,
        device=WHISPER_DEVICE,
        compute_type=WHISPER_COMPUTE_TYPE,
        cpu_threads=CPU_THREADS,
        num_workers=1,
        download_root=str(WORK / "models"),
    )
    return model, time.perf_counter() - begin


# CONTRACT: A = VAD 없음, B = Silero VAD. fusion은 B만 사용한다.
def transcribe_whisper(model, audio_path, out_dir, keys=("A", "B")):
    """같은 모델로 A(VAD 없음)와 B(Silero VAD)를 차례로 실행함"""
    import soundfile as sf

    audio, sr = sf.read(audio_path, dtype="float32")
    vad_data = analyze_vad(audio, sr, out_dir) if "B" in keys else None
    for key in keys:
        if key not in NAMES:
            raise ValueError("Whisper 방식은 A 또는 B여야 함")
        vad = key == "B"
        print(f"\n{key}. {NAMES[key]} 전사 시작", flush=True)
        begin = time.perf_counter()
        if vad and not vad_data["sample_spans"]:
            # 음성으로 감지된 구간이 없으면 무음 환각을 피하려고 디코딩을 건너뜀
            iterator, info = iter(()), None
        else:
            iterator, info = model.transcribe(
                audio, **get_whisper_vad_options(vad), **WHISPER_OPTIONS
            )
        segments = []
        for segment in iterator:  # generator를 끝까지 순회해야 전사가 완료됨
            segments.append(dataclasses.asdict(segment))
            print(
                f"{key} [{format_timestamp(segment.start)} --> {format_timestamp(segment.end)}] {segment.text}",
                flush=True,
            )
        elapsed = time.perf_counter() - begin
        result = dict(
            model=f"Systran/faster-whisper-{WHISPER_MODEL_SIZE}",
            device=WHISPER_DEVICE,
            compute_type=WHISPER_COMPUTE_TYPE,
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
        save_json(out_dir / f"{key}.json", result)
        export_transcript(result, out_dir, key)
        print(f"{key}. 전사 완료: {elapsed:.3f}초", flush=True)
