import hashlib
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from speech import audio


def test_extract_audio_hashes_wav_without_reading_whole_file(tmp_path, monkeypatch):
    source = tmp_path / "clip.mp4"
    source.touch()
    wav_path = tmp_path / "audio.wav"
    metadata_dir = tmp_path / "work"
    metadata_dir.mkdir()
    wav_bytes = b"pcm-audio" * 100

    monkeypatch.setattr(audio, "probe_media", lambda _: (1.0, True))
    monkeypatch.setattr(
        audio.subprocess,
        "run",
        lambda command, **kwargs: Path(command[-1]).write_bytes(wav_bytes),
    )
    monkeypatch.setitem(
        sys.modules,
        "soundfile",
        SimpleNamespace(info=lambda _: SimpleNamespace(
            duration=1.0, samplerate=16000, channels=1, subtype="PCM_16"
        )),
    )
    monkeypatch.setattr(
        Path, "read_bytes",
        lambda _: pytest.fail("WAV hashing must not load the whole file into memory"),
    )

    result = audio.extract_audio(source, wav_path, metadata_dir)

    assert result["audio_sha256"] == hashlib.sha256(wav_bytes).hexdigest()
    saved = json.loads((metadata_dir / "audio_metadata.json").read_text())
    assert saved["audio_sha256"] == result["audio_sha256"]
