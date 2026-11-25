"""A1/A2 모듈 단독 FP32 계측 래퍼 (컨테이너 안, fusion/·speech/·audio_events/ 수정 없음; import·monkeypatch만).
  python /harness/wrap_module.py VIDEO --module video_score|speech_transcription|audio_events --out result.json --work DIR
(scene_split 은 wrap_scene_split.py.) 한 프로세스에서 모델 로드 cold(첫 로드) → 처리 → 로드 warm(같은 프로세스 두 번째)을 잰다.
stages[module] = cold 로드 + 처리(= fusion.run 의 단계 시간과 같은 정의, 오디오 추출 제외).
stage_detail_s: 하위 항목(디코딩·전처리·추론·I/O)별 누적 시간. rss_peak_mib: ru_maxrss."""
import argparse, gc, json, resource, sys, time
from pathlib import Path

T0 = time.perf_counter()
ap = argparse.ArgumentParser()
ap.add_argument("video", type=Path)
ap.add_argument("--module", required=True, choices=["video_score", "speech_transcription", "audio_events"])
ap.add_argument("--out", type=Path, required=True)
ap.add_argument("--work", type=Path, required=True)
ap.add_argument("--ckpt", type=Path, default=Path("/models/r2plus1d18/best_randomsplit.pt"))
a = ap.parse_args()

import cv2, torch  # noqa: E402
from fusion import run as frun, visual  # noqa: E402
from fusion.timeline import shot_windows, shots_from_cuts  # noqa: E402

pc = time.perf_counter
detail = {"import_s": round(pc() - T0, 3), "torch_threads": torch.get_num_threads()}
acc = {}


def timed(name, fn):
    """fn 을 감싸 호출 시간·횟수를 acc 에 누적."""
    def w(*x, **k):
        s = pc()
        try:
            return fn(*x, **k)
        finally:
            acc.setdefault(name, [0.0, 0])
            acc[name][0] += pc() - s
            acc[name][1] += 1
    return w


def vm_rss_mib():
    for line in open("/proc/self/status"):
        if line.startswith("VmRSS"):
            return int(line.split()[1]) / 1024


cap = cv2.VideoCapture(str(a.video))
duration = cap.get(cv2.CAP_PROP_FRAME_COUNT) / cap.get(cv2.CAP_PROP_FPS)
cap.release()
shots = shots_from_cuts([], duration)  # 기준선 5분 영상은 숏 1개(컷 없음). 장면 분할 시간은 이 래퍼에 포함하지 않는다
a.work.mkdir(parents=True, exist_ok=True)
t = pc()
wav = frun.prepare_audio(a.video, a.work) if a.module != "video_score" else None
if wav is not None:
    detail["audio_extract_s"] = round(pc() - t, 3)

# soundfile 입출력 시간(wav 읽기·쓰기) — A2 의 입출력 항목
import soundfile as sf  # noqa: E402
sf.read = timed("wav_read", sf.read)
sf.write = timed("wav_write", sf.write)

rss0 = vm_rss_mib()
if a.module == "video_score":
    windows = shot_windows(shots)
    t = pc(); model = visual.load_model(a.ckpt, torch.device("cpu")); cold = pc() - t
    detail["rss_after_load_mib"] = round(vm_rss_mib(), 1)
    visual._read_frames = timed("decode_seek_read_rgb", visual._read_frames)
    import r2plus1d_training.video as rv
    rv.preprocess_video = timed("preprocess", rv.preprocess_video)
    model.forward = timed("inference", model.forward)
    t = pc(); out = visual.score_windows(model, a.video, windows, torch.device("cpu")); proc = pc() - t
    detail["subclips"] = len(out[0].get("subclip_scores", [])) if out else 0
    del model; gc.collect()
    t = pc(); model = visual.load_model(a.ckpt, torch.device("cpu")); warm = pc() - t
elif a.module == "speech_transcription":
    import speech.whisper_transcriber as wt
    t = pc(); model, _ = wt.load_model(); cold = pc() - t
    detail["rss_after_load_mib"] = round(vm_rss_mib(), 1)
    wt.load_model = lambda: (model, 0.0)  # fusion.run.transcribe 가 import 시점에 이 값을 가져간다
    wt.transcribe_whisper = timed("whisper_transcribe_call", wt.transcribe_whisper)
    t = pc(); segs = frun.transcribe(wav, shots, a.work); proc = pc() - t
    detail["segments"] = len(segs)
    from faster_whisper import WhisperModel
    from speech.config import CPU_THREADS, WHISPER_COMPUTE_TYPE, WHISPER_DEVICE, WHISPER_MODEL_SIZE, WORK
    del model; gc.collect()
    t = pc()
    model = WhisperModel(WHISPER_MODEL_SIZE, device=WHISPER_DEVICE, compute_type=WHISPER_COMPUTE_TYPE,
                         cpu_threads=CPU_THREADS, num_workers=1, download_root=str(WORK / "models"))
    warm = pc() - t
else:
    from audio_events import yamnet
    t = pc(); yamnet._load(); cold = pc() - t
    detail["rss_after_load_mib"] = round(vm_rss_mib(), 1)
    orig_model = yamnet._model
    yamnet._model = timed("inference", orig_model)
    yamnet._model.class_map_path = orig_model.class_map_path  # _scores 가 호출한다(추론 시간 분리용 래퍼)
    t = pc(); patches, short = yamnet.run_shots(wav, shots); proc = pc() - t
    detail["patches"] = len(patches)
    yamnet._model = None
    t = pc(); yamnet._load(); warm = pc() - t

detail |= {"model_load_cold_s": round(cold, 3), "process_s": round(proc, 3), "model_load_warm_s": round(warm, 3),
           "rss_before_load_mib": round(rss0, 1)}
for k, (sec, n) in acc.items():
    if not k.startswith("_"):
        detail[f"{k}_s"] = round(sec, 3)
        detail[f"{k}_n"] = n
total = cold + proc
a.out.parent.mkdir(parents=True, exist_ok=True)
a.out.write_text(json.dumps({
    "performance": {"scope": f"wrap_module {a.module}: stage = cold load + process", "elapsed_ms": round((pc() - T0) * 1000),
                    "stages": {a.module: {"elapsed_ms": round(total * 1000)}}},
    "stage_detail_s": detail,
    "rss_peak_mib": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)}, indent=2), encoding="utf-8")
print("done", a.module, round(total, 2), "s")
