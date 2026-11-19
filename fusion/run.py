"""영상 1개 → 후보 이벤트 JSON.  python -m fusion.run VIDEO --ckpt best.pt --out out.json"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import threading
import time

from .evidence import AUDIO_THRESHOLD, build_events, split_presented
from .timeline import shot_windows, shots_from_cuts, to_ms

# CONTRACT: 단계 이름은 BE 명세(FusionProgress.stages)와 같아야 한다.
STAGES = ("scene_split", "audio_extract", "video_score", "speech_transcription",
          "audio_events", "event_assembly")
THRESHOLD = 0.5  # 기본 고정값이며 validation으로 정해진 값이 아님


def prepare_audio(video, work):
    """영상에서 16 kHz 모노 wav를 뽑는다. 오디오 트랙이 없으면 None. Whisper·YAMNet이 공유한다."""
    from speech.audio import extract_audio, probe_media

    if not probe_media(video)[1]:
        return None
    work.mkdir(parents=True, exist_ok=True)
    wav = work / "audio.wav"
    extract_audio(video, wav, work)
    return wav


def transcribe(wav, shots, work):
    """Whisper+VAD(B)를 샷별로 실행하고 원본 영상 시각으로 반환한다."""
    from speech.whisper_transcriber import load_model, transcribe_whisper
    import soundfile as sf

    if wav is None:
        return []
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
    return segments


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
    p.add_argument("--progress-file", type=Path, help="단계별 진행 상태(pending/running/done/failed) JSON을 이 경로에 갱신")
    p.add_argument("--work", type=Path, default=Path("work"))
    p.add_argument("--threshold", type=float, default=THRESHOLD)
    p.add_argument("--skip-speech", action="store_true")
    p.add_argument("--skip-audio", action="store_true", help="YAMNet 없는 버전으로 실행(비교용)")
    p.add_argument("--no-gate", action="store_true", help="영상 단독 후보도 events에 제시(게이트 해제, 비교용)")
    p.add_argument("--audio-threshold", type=float, default=AUDIO_THRESHOLD)
    p.add_argument("--audio-unit", choices=["shot", "whole"], default="shot")
    a = p.parse_args()

    pipeline_started = time.perf_counter()
    stage_timings = {}

    stage_state = {name: "pending" for name in STAGES}
    # CONSTRAINT: 영상 점수화와 음성 전사가 병렬이라 상태 갱신에 락이 필요하다.
    stage_lock = threading.Lock()

    def mark_stage(name, state):
        if not a.progress_file:
            return
        with stage_lock:
            stage_state[name] = state
            # WHY: 임시 파일에 쓴 뒤 교체해야 worker가 쓰다 만 JSON을 읽지 않는다.
            tmp = a.progress_file.with_suffix(".tmp")
            tmp.write_text(json.dumps(stage_state), encoding="utf-8")
            tmp.replace(a.progress_file)

    def timed(name, operation):
        started = time.perf_counter()
        mark_stage(name, "running")
        try:
            result = operation()
            mark_stage(name, "done")
            return result
        except BaseException:
            mark_stage(name, "failed")
            raise
        finally:
            ended = time.perf_counter()
            stage_timings[name] = {
                "start_ms": round((started - pipeline_started) * 1000),
                "end_ms": round((ended - pipeline_started) * 1000),
                "elapsed_ms": round((ended - started) * 1000),
            }

    import torch
    from audio_events import yamnet
    from shot_split.api import detect
    from .visual import CLIP_LEN, TRAIN_STRIDE_SEC, load_model, probe_video, score_windows, stride_for

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    def split_video():
        cuts, duration = detect(a.video)
        shots = shots_from_cuts(cuts, duration)
        meta = probe_video(a.video)
        return cuts, duration, shots, meta, shot_windows(shots)

    cuts, duration, shots, meta, windows = timed("scene_split", split_video)

    def score_video():
        model = load_model(a.ckpt, device)
        result = score_windows(model, a.video, windows, device)
        del model
        if device.type == "cuda":
            torch.cuda.empty_cache()
        return result

    wav = timed("audio_extract", lambda: prepare_audio(a.video, a.work))  # shared WAV for speech and audio events
    if a.skip_speech:
        scored = timed("video_score", score_video)
        segments = []
    else:
        from speech.config import WHISPER_DEVICE

        scored, segments = run_modalities(
            lambda: timed("video_score", score_video),
            lambda: timed("speech_transcription", lambda: transcribe(wav, shots, a.work)),
            WHISPER_DEVICE,
        )
    failed = [w for w in scored if w["score"] is None]
    scored = [w for w in scored if w["score"] is not None]

    audio_ran = yamnet.AVAILABLE and wav is not None and not a.skip_audio
    # WHY: 두 torch 모델이 끝난 뒤 순차 실행. TF는 CPU 고정이라 VRAM과 겹치지 않는다.
    short_shots = []
    def analyze_audio():
        if not audio_ran:
            return [], []
        if a.audio_unit == "shot":
            return yamnet.run_shots(wav, shots)
        return yamnet.run(wav), []

    patches, short_shots = timed("audio_events", analyze_audio)

    def assemble_events():
        result_events = build_events(
            shots, scored, patches, segments, a.threshold, audio_ran, a.audio_threshold
        )
        result_suppressed = []
        if not a.no_gate:  # Show only candidates supported by both modalities.
            result_events, result_suppressed = split_presented(result_events)
        return result_events, result_suppressed

    events, suppressed = timed("event_assembly", assemble_events)

    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps({
        "video": str(a.video), "duration_ms": to_ms(duration), "shots": shots,
        "windows": scored, "decode_failed_windows": failed, "events": events,
        "suppressed_events": suppressed,
        "speech_segments": segments,
        "audio_patches": patches, "audio_short_shots": short_shots,  # CONTRACT: fusion.ablation이 이 두 키로 재계산한다.
        "settings": {"analysis_unit": "shot", "speech_unit": "shot", "threshold": a.threshold,
                     "gate": "none" if a.no_gate else "visual_and_audio", "yamnet": yamnet.AVAILABLE, "audio_unit": a.audio_unit, "audio_threshold": a.audio_threshold, "audio_track": wav is not None, "video_meta": meta,
                     "sampling": {"train_stride_sec": round(TRAIN_STRIDE_SEC, 4),
                                  "stride_frames": stride_for(meta["fps"]), "clip_len": CLIP_LEN}},
        "performance": {"scope": "fusion.run; excludes queue wait, subprocess startup, and JSON serialization",
                        "elapsed_ms": round((time.perf_counter() - pipeline_started) * 1000),
                        "stages": stage_timings},
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"숏 {len(shots)}개, 분석 구간 {len(scored)}개, 이벤트 {len(events)}개 → {a.out}")


if __name__ == "__main__":
    main()
