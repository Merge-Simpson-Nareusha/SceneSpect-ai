#!/usr/bin/env python3
"""로컬 파일 한국어 전사. 다른 코드에서는 transcribe_file()을 호출합니다."""
import argparse
from functools import lru_cache
from pathlib import Path
import shutil
import subprocess
import tempfile

BASE_DIR = Path(__file__).resolve().parent
INPUT_DIR = BASE_DIR / "local_video" / "videos"
OUTPUT_DIR = BASE_DIR / "local_video" / "outputs"
MODEL_CACHE = BASE_DIR / "work" / "models"
MODEL_SIZE = "medium"
CPU_THREADS = 6
VAD_OPTIONS = dict(
    threshold=0.45, min_speech_duration_ms=0,
    min_silence_duration_ms=1500, speech_pad_ms=500,
)
MEDIA_EXTENSIONS = {
    ".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v", ".flv", ".wmv",
    ".mpg", ".mpeg", ".ts", ".mts", ".3gp",
    ".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg",
}


def _timestamp(seconds):
    milliseconds = max(0, round(seconds * 1000))
    hours, milliseconds = divmod(milliseconds, 3600000)
    minutes, milliseconds = divmod(milliseconds, 60000)
    seconds, milliseconds = divmod(milliseconds, 1000)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}.{milliseconds:03d}"


@lru_cache(maxsize=1)
def _get_model():
    """첫 발화 전사 때만 모델을 불러오고 다음 파일에서 재사용합니다."""
    from faster_whisper import WhisperModel

    return WhisperModel(
        str(MODEL_SIZE), device="cpu", compute_type="int8",
        cpu_threads=CPU_THREADS, num_workers=1, download_root=str(MODEL_CACHE),
    )


def _save(segments, output_dir):
    output_dir = Path(output_dir).expanduser().resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    text = "".join(segment["text"] for segment in segments)
    cues = []
    for index, segment in enumerate(segments, 1):
        start = _timestamp(segment["start"]).replace(".", ",")
        end = _timestamp(segment["end"]).replace(".", ",")
        cues.append(f"{index}\n{start} --> {end}\n{segment['text']}\n")
    for name, contents in {"transcript.txt": text, "transcript.srt": "\n".join(cues)}.items():
        temporary = output_dir / (name + ".tmp")
        temporary.write_text(contents, encoding="utf-8")
        temporary.replace(output_dir / name)
    return str(output_dir / "transcript.txt"), str(output_dir / "transcript.srt")


def transcribe_file(input_path, output_dir=None, *, use_vad=True):
    """전사문·시간을 반환합니다. output_dir 지정 시 TXT·SRT도 저장합니다.

    반환값: {"text": str, "segments": [{"start": float, "end": float,
    "text": str}], "txt_path": str | None, "srt_path": str | None}
    """
    if type(use_vad) is not bool:
        raise TypeError("use_vad는 True 또는 False여야 합니다.")
    source = Path(input_path).expanduser().resolve()
    if not source.is_file():
        raise FileNotFoundError(f"입력 파일을 찾을 수 없습니다: {source}")
    if shutil.which("ffmpeg") is None:
        raise RuntimeError("FFmpeg 설치가 필요합니다: brew install ffmpeg")
    import numpy as np
    import soundfile as sf
    from faster_whisper.vad import VadOptions, get_speech_timestamps

    segments = []
    with tempfile.TemporaryDirectory(prefix="whisper_audio_") as temporary:
        audio_path = Path(temporary) / "audio.wav"
        decoded = subprocess.run(
            ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
             "-i", str(source), "-map", "0:a:0", "-vn", "-ac", "1",
             "-ar", "16000", "-c:a", "pcm_s16le", str(audio_path)],
            capture_output=True, text=True,
        )
        if decoded.returncode:
            raise ValueError(f"오디오를 추출할 수 없습니다: {decoded.stderr.strip()}")
        audio, sample_rate = sf.read(audio_path, dtype="float32")
        if sample_rate != 16000 or audio.ndim != 1 or not np.isfinite(audio).all():
            raise ValueError("16kHz 모노의 정상 음성이 필요합니다.")
        speech = (get_speech_timestamps(audio, VadOptions(**VAD_OPTIONS), sampling_rate=sample_rate)
                  if use_vad and len(audio) else bool(len(audio)))
        if speech:
            iterator, _ = _get_model().transcribe(
                audio, language="ko", task="transcribe", beam_size=5,
                temperature=0.0, condition_on_previous_text=True,
                word_timestamps=True, initial_prompt=None,
                hallucination_silence_threshold=2.0,
                vad_filter=use_vad, vad_parameters=dict(VAD_OPTIONS) if use_vad else None,
            )
            for segment in iterator:
                segments.append(dict(start=segment.start, end=segment.end, text=segment.text))
                print(f"[{_timestamp(segment.start)} ~ {_timestamp(segment.end)}] {segment.text}", flush=True)
    txt_path, srt_path = _save(segments, output_dir) if output_dir is not None else (None, None)
    return {
        "text": "".join(segment["text"] for segment in segments),
        "segments": segments, "txt_path": txt_path, "srt_path": srt_path,
    }


def _find_files(source):
    if source.is_file():
        return [source]
    if not source.is_dir():
        raise FileNotFoundError(f"입력 파일 또는 폴더를 찾을 수 없습니다: {source}")
    return sorted(
        path for path in source.rglob("*")
        if path.is_file() and path.suffix.lower() in MEDIA_EXTENSIONS
        and not any(part.startswith(".") for part in path.relative_to(source).parts)
        and not path.is_relative_to(OUTPUT_DIR.resolve())
        and not path.is_relative_to(MODEL_CACHE.parent.resolve())
    )


def main():
    parser = argparse.ArgumentParser(description="Whisper 로컬 영상·음성 전사")
    parser.add_argument("--input", type=Path, help="전사할 파일 또는 폴더")
    parser.add_argument("--output", type=Path, default=OUTPUT_DIR, help="TXT·SRT 저장 폴더")
    parser.add_argument("--no-vad", action="store_true", help="VAD 없이 일반 Whisper 전사")
    args = parser.parse_args()
    if args.input is None:
        INPUT_DIR.mkdir(parents=True, exist_ok=True)
    source = (args.input if args.input is not None else INPUT_DIR).expanduser().resolve()
    try:
        files = _find_files(source)
    except FileNotFoundError as error:
        print(error)
        return 1
    if not files:
        print(f"영상·음성 파일을 넣어 주세요: {source}")
        return 0
    failures = 0
    for index, path in enumerate(files, 1):
        relative = Path(path.name) if source.is_file() else path.relative_to(source)
        print(f"\n[{index}/{len(files)}] {relative}", flush=True)
        try:
            result = transcribe_file(path, args.output.expanduser().resolve() / relative, use_vad=not args.no_vad)
            for segment in result["segments"]:
                print(f"[{_timestamp(segment['start'])} --> {_timestamp(segment['end'])}] {segment['text']}", flush=True)
            if not result["segments"]:
                print("감지된 발화가 없어 빈 전사문을 저장했습니다.", flush=True)
            print(f"저장: {result['txt_path']}\n저장: {result['srt_path']}", flush=True)
        except Exception as error:
            failures += 1
            print(f"전사 실패: {relative}\n{error}", flush=True)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
