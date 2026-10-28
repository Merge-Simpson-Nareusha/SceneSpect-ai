"""영상 1개 → 후보 이벤트 JSON.  python -m fusion.run VIDEO --ckpt best.pt --out out.json"""
import argparse
import json
from pathlib import Path

from .evidence import build_events
from .timeline import shots_from_cuts, to_ms, windows_in_shot

WINDOW_MS = 5000  # RWF-2000 클립 길이와 맞춘 초기값 (미확정)
THRESHOLD = 0.5  # 기본 고정값이며 validation으로 정해진 값이 아님


def transcribe(video, work):
    """Whisper+VAD(B) 전사 → [{start_ms,end_ms,text}]. 오디오 트랙이 없으면 ([], None)."""
    from speech.audio import extract_audio, probe_media
    from speech.whisper_transcriber import load_model, transcribe_whisper

    if not probe_media(video)[1]:
        return [], None
    work.mkdir(parents=True, exist_ok=True)
    wav = work / "audio.wav"
    extract_audio(video, wav, work)
    model, _ = load_model()
    transcribe_whisper(model, wav, work, keys=("B",))
    data = json.loads((work / "B.json").read_text(encoding="utf-8"))
    return [{"start_ms": to_ms(s["start"]), "end_ms": to_ms(s["end"]), "text": s["text"].strip()}
            for s in data["segments"]], wav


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
    windows = [w for s in shots for w in windows_in_shot(s, WINDOW_MS)]
    scored = score_windows(load_model(a.ckpt, device), a.video, windows, device)
    failed = [w for w in scored if w["score"] is None]
    scored = [w for w in scored if w["score"] is not None]

    segments, wav = ([], None) if a.skip_speech else transcribe(a.video, a.work)
    patches = yamnet.run(wav) if wav else []
    events = build_events(shots, scored, patches, segments, a.threshold, yamnet.AVAILABLE and wav is not None)

    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps({
        "video": str(a.video), "duration_ms": to_ms(duration), "shots": shots,
        "windows": scored, "decode_failed_windows": failed, "events": events,
        "settings": {"window_ms": WINDOW_MS, "threshold": a.threshold, "yamnet": yamnet.AVAILABLE},
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"숏 {len(shots)}개, 윈도우 {len(scored)}개, 이벤트 {len(events)}개 → {a.out}")


if __name__ == "__main__":
    main()
