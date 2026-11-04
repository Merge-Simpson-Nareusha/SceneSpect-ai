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
            # CONTRACT: 모노 16kHz PCM WAV. 전체 오디오를 한 번 변환하고 샷 구간은 이후에 자른다.
            "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le",
            str(wav_path),
        ],
        check=True,
    )
    props = sf.info(wav_path)
    data = dict(
        source=str(source),
        title=source.stem,
        format=source.suffix.lstrip(".").lower(),
        duration=duration if duration is not None else props.duration,
        audio_duration=props.duration,
        audio_sha256=hashlib.sha256(wav_path.read_bytes()).hexdigest(),
        sample_rate=props.samplerate,
        channels=props.channels,
        subtype=props.subtype,
    )
    save_json(out_dir / "audio_metadata.json", data)
    print(f"음성 추출 완료: {props.duration:.3f}초", flush=True)
    return data
