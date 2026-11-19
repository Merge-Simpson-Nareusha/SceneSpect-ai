"""FFmpeg로 로컬 영상에서 공통 WAV를 추출함"""

import hashlib
import json
import subprocess

from .utils import save_json


def probe_media(path):
    """ffprobe로 길이와 오디오 트랙 존재 여부를 확인함"""
    result = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration:stream=codec_type",
            "-of", "json", str(path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    data = json.loads(result.stdout)
    has_audio = any(s.get("codec_type") == "audio" for s in data.get("streams", []))
    duration = data.get("format", {}).get("duration")
    return (float(duration) if duration else None), has_audio


def extract_audio(source, wav_path, out_dir):
    """로컬 파일을 16kHz mono PCM WAV로 변환하고 메타데이터를 저장함"""
    import soundfile as sf

    duration, has_audio = probe_media(source)
    if not has_audio:
        raise ValueError("오디오 트랙이 없는 파일임")
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(source),
            "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le",
            str(wav_path),
        ],
        check=True,
    )
    props = sf.info(wav_path)
    audio_hash = hashlib.sha256()
    with wav_path.open("rb") as audio_file:
        for chunk in iter(lambda: audio_file.read(1024 * 1024), b""):
            audio_hash.update(chunk)
    data = dict(
        source=str(source),
        title=source.stem,
        format=source.suffix.lstrip(".").lower(),
        duration=duration if duration is not None else props.duration,
        audio_duration=props.duration,
        audio_sha256=audio_hash.hexdigest(),
        sample_rate=props.samplerate,
        channels=props.channels,
        subtype=props.subtype,
    )
    save_json(out_dir / "audio_metadata.json", data)
    print(f"음성 추출 완료: {props.duration:.3f}초", flush=True)
    return data
