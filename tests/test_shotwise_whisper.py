import inspect
import json
import sys
import threading
from pathlib import Path
from types import SimpleNamespace

from fusion import run as fusion_run


def test_transcribe_slices_audio_per_shot_and_restores_absolute_times(tmp_path, monkeypatch):
    assert "shots" in inspect.signature(fusion_run.transcribe).parameters

    from speech import audio, whisper_transcriber

    monkeypatch.setattr(audio, "probe_media", lambda _: (2.0, True))
    monkeypatch.setattr(audio, "extract_audio", lambda _, wav, __: Path(wav).touch())
    loads = []
    calls = []
    chunks = []
    monkeypatch.setattr(whisper_transcriber, "load_model", lambda: (loads.append("load") or object(), 0))

    def read_audio(path, dtype):
        return list(range(2000)), 1000

    def write_audio(path, samples, sample_rate):
        chunks.append((Path(path).parent.name, samples, sample_rate))
        Path(path).write_bytes(b"wav")

    monkeypatch.setitem(sys.modules, "soundfile", SimpleNamespace(read=read_audio, write=write_audio))

    def transcribe_whisper(model, wav, out_dir, keys):
        calls.append((Path(wav).parent.name, keys))
        segments = [{"start": 0.8, "end": 1.2, "text": " speech "}] if Path(wav).parent.name == "S0001" else [
            {"start": 0.1, "end": 0.2, "text": " next "}
        ]
        (Path(out_dir) / "B.json").write_text(json.dumps({"segments": segments}), encoding="utf-8")

    monkeypatch.setattr(whisper_transcriber, "transcribe_whisper", transcribe_whisper)
    shots = [
        {"shot_id": "S0001", "start_ms": 0, "end_ms": 1000},
        {"shot_id": "S0002", "start_ms": 1000, "end_ms": 2000},
    ]

    wav = fusion_run.prepare_audio(tmp_path / "clip.mp4", tmp_path / "work")
    segments = fusion_run.transcribe(wav, shots, tmp_path / "work")

    assert len(loads) == 1
    assert calls == [("S0001", ("B",)), ("S0002", ("B",))]
    assert [(shot, samples[0], samples[-1], rate) for shot, samples, rate in chunks] == [
        ("S0001", 0, 999, 1000), ("S0002", 1000, 1999, 1000)
    ]
    assert segments == [
        {"shot_id": "S0001", "start_ms": 800, "end_ms": 1000, "text": "speech"},
        {"shot_id": "S0002", "start_ms": 1100, "end_ms": 1200, "text": "next"},
    ]
    assert wav == tmp_path / "work" / "audio.wav"


def test_cpu_whisper_and_visual_tasks_run_concurrently():
    assert callable(getattr(fusion_run, "run_modalities", None))
    rendezvous = threading.Barrier(2)

    def task(result):
        rendezvous.wait(timeout=3)
        return result

    assert fusion_run.run_modalities(lambda: task("visual"), lambda: task("speech"), "cpu") == (
        "visual", "speech"
    )


def test_cuda_whisper_runs_after_visual_to_limit_vram_contention():
    assert callable(getattr(fusion_run, "run_modalities", None))
    order = []

    def task(result):
        order.append(result)
        return result

    assert fusion_run.run_modalities(lambda: task("visual"), lambda: task("speech"), "cuda") == (
        "visual", "speech"
    )
    assert order == ["visual", "speech"]
