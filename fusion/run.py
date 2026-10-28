"""영상 1개 → 후보 이벤트 JSON.  python -m fusion.run VIDEO --ckpt best.pt --out out.json"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path

from .evidence import build_events
from .timeline import shot_windows, shots_from_cuts, to_ms

THRESHOLD = 0.5  # 기본 고정값이며 validation으로 정해진 값이 아님


def transcribe(video, shots, work):
    """Whisper+VAD(B)를 샷별로 실행하고 원본 영상 시각으로 반환한다."""
    from speech.audio import extract_audio, probe_media
    from speech.whisper_transcriber import load_model, transcribe_whisper
    import soundfile as sf

    if not probe_media(video)[1]:
        return [], None
    work.mkdir(parents=True, exist_ok=True)
    wav = work / "audio.wav"
    extract_audio(video, wav, work)
    audio, sample_rate = sf.read(wav, dtype="float32")
    model, _ = load_model()
    segments = []
    for shot in shots:
        first = round(shot["start_ms"] * sample_rate / 1000)
        last = round(shot["end_ms"] * sample_rate / 1000)
        samples = audio[first:last]
        if len(samples) == 0:
            continue
        shot_work = work / shot["shot_id"]
        shot_work.mkdir(parents=True, exist_ok=True)
        shot_wav = shot_work / "audio.wav"
        sf.write(shot_wav, samples, sample_rate)
        transcribe_whisper(model, shot_wav, shot_work, keys=("B",))
        data = json.loads((shot_work / "B.json").read_text(encoding="utf-8"))
        for segment in data["segments"]:
            start = max(shot["start_ms"], shot["start_ms"] + to_ms(segment["start"]))
            end = min(shot["end_ms"], shot["start_ms"] + to_ms(segment["end"]))
            if end > start:
                segments.append({"shot_id": shot["shot_id"], "start_ms": start,
                                 "end_ms": end, "text": segment["text"].strip()})
    return segments, wav


def run_modalities(visual, speech, whisper_device):
    """Run modalities together for CPU Whisper; serialize two GPU models."""
    if str(whisper_device).lower() != "cpu":
        return visual(), speech()
    with ThreadPoolExecutor(max_workers=1) as pool:
        speech_result = pool.submit(speech)
        visual_result = visual()
        return visual_result, speech_result.result()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("video", type=Path)
    p.add_argument("--ckpt", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--work", type=Path, default=Path("work"))
    p.add_argument("--threshold", type=float, default=THRESHOLD)
    p.add_argument("--skip-speech", action="store_true")
    a = p.parse_args()

    import torch
    from audio_events import yamnet
    from shot_split.api import detect
    from .visual import load_model, score_windows

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    cuts, duration = detect(a.video)
    shots = shots_from_cuts(cuts, duration)
    windows = shot_windows(shots)  # 숏 1개 = 분석 1회, 길이 제한 없음

    def score_video():
        model = load_model(a.ckpt, device)
        result = score_windows(model, a.video, windows, device)
        del model
        if device.type == "cuda":
            torch.cuda.empty_cache()
        return result

    if a.skip_speech:
        scored = score_video()
        segments, wav = [], None
    else:
        from speech.config import WHISPER_DEVICE

        scored, (segments, wav) = run_modalities(
            score_video, lambda: transcribe(a.video, shots, a.work), WHISPER_DEVICE
        )
    failed = [w for w in scored if w["score"] is None]
    scored = [w for w in scored if w["score"] is not None]

    patches = yamnet.run(wav) if wav else []
    events = build_events(shots, scored, patches, segments, a.threshold, yamnet.AVAILABLE and wav is not None)

    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps({
        "video": str(a.video), "duration_ms": to_ms(duration), "shots": shots,
        "windows": scored, "decode_failed_windows": failed, "events": events,
        "settings": {"analysis_unit": "shot", "speech_unit": "shot", "threshold": a.threshold,
                     "yamnet": yamnet.AVAILABLE},
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"숏 {len(shots)}개, 분석 구간 {len(scored)}개, 이벤트 {len(events)}개 → {a.out}")


if __name__ == "__main__":
    main()
