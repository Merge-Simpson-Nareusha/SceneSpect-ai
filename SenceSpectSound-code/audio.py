"""yt-dlp 다운로드와 FFmpeg 음성 추출."""

import hashlib
import json
from pathlib import Path
import shutil
import subprocess

from utils import save_json

from config import (
    NODE_PATH,
    OUT,
    RUN,
    START,
    VIDEO_URL,
)


def extract_audio():
    """yt-dlp로 음성을 받고 FFmpeg로 시작 시간 이후의 공통 WAV를 만듭니다."""
    import yt_dlp
    import soundfile as sf

    opts = dict(
        format="bestaudio/best",
        noplaylist=True,
        outtmpl=str(RUN / "source.%(ext)s"),
        retries=3,
        socket_timeout=30,
    )
    node = str(NODE_PATH) if NODE_PATH else shutil.which("node")
    deno = shutil.which("deno")
    if node:
        opts["js_runtimes"] = {"node": {"path": node}}
    elif deno:
        opts["js_runtimes"] = {"deno": {"path": deno}}
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(VIDEO_URL, download=True)
        source = Path(ydl.prepare_filename(info))
    if info.get("is_live"):
        raise ValueError("실시간 방송이 아닌, 길이가 정해진 영상을 사용하세요.")
    if START >= info["duration"]:
        raise ValueError("URL의 시작 시간이 영상 길이보다 깁니다.")
    audio = RUN / "audio.wav"
    # 디코딩 후 시작 시간을 잘라, 세 방식에 동일한 16kHz mono PCM을 제공합니다.
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(source),
            "-ss",
            str(START),
            "-vn",
            "-ac",
            "1",
            "-ar",
            "16000",
            "-c:a",
            "pcm_s16le",
            str(audio),
        ],
        check=True,
    )
    props = sf.info(audio)
    data = {
        k: info.get(k)
        for k in ("id", "title", "channel", "duration", "availability", "format_id")
    }
    data.update(
        url=VIDEO_URL,
        start=START,
        audio_duration=props.duration,
        audio_sha256=hashlib.sha256(audio.read_bytes()).hexdigest(),
        sample_rate=props.samplerate,
        channels=props.channels,
        subtype=props.subtype,
    )
    save_json(OUT / "audio_metadata.json", data)
    print("음성 추출 완료:", json.dumps(data, ensure_ascii=False), flush=True)
