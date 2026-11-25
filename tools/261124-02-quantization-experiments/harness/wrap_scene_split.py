"""scene_split 단계만 단독 실행·계측하는 래퍼 (컨테이너 안에서 실행, fusion/·shot_split/ 수정 없음).
  python /harness/wrap_scene_split.py VIDEO --out result.json --work DIR [--mode full|decode]
full  : shot_split.api.detect 와 같은 순서(CLIP 로드 → 1차 프레임·임베딩 → 병합 → 2차 정밀)를 하위 단계별로 시간 측정.
decode: 모델 없이 프레임 디코딩(cap.read)과 샘플링 전처리(HSV·리사이즈)만 측정(A2: 디코딩 비중).
결과는 fusion.run 과 같은 performance 형식 + stage_detail_s, rss_peak_mib."""
import argparse, json, resource, time
from pathlib import Path

T0 = time.perf_counter()
ap = argparse.ArgumentParser()
ap.add_argument("video", type=Path)
ap.add_argument("--out", type=Path, required=True)
ap.add_argument("--work", type=Path)
ap.add_argument("--mode", choices=["full", "decode"], default="full")
a = ap.parse_args()

import cv2, torch  # noqa: E402
from shot_split import detector  # noqa: E402
from shot_split.config import INTERVAL, MODEL_NAME  # noqa: E402
from shot_split.utils import get_device, get_histogram  # noqa: E402

pc = time.perf_counter
detail = {"import_s": pc() - T0, "torch_threads": torch.get_num_threads()}


def rss_mib():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024  # Linux: KiB


t_stage = pc()
if a.mode == "full":
    from transformers import CLIPModel, CLIPProcessor
    device = get_device()
    t = pc()
    processor = CLIPProcessor.from_pretrained(MODEL_NAME)
    t_proc = pc() - t
    t = pc()
    model = CLIPModel.from_pretrained(MODEL_NAME).to(device)
    detail |= {"clip_load_s": t_proc + (pc() - t), "clip_processor_load_s": t_proc}
    embed = [0.0, 0]
    orig = detector._embed_batch

    def timed(*args, **kw):
        s = pc()
        r = orig(*args, **kw)
        embed[0] += pc() - s
        embed[1] += 1
        return r

    detector._embed_batch = timed
    t = pc()
    cands, duration, fps = detector.detect_video_changes(a.video, model, processor, device)
    first = pc() - t
    detail |= {"pass1_total_s": first, "clip_embed_s": embed[0], "embed_batches": embed[1],
               "decode_prep_s": first - embed[0]}  # 디코딩+HSV+리사이즈+PIL 변환(임베딩 제외)
    t = pc()
    coarse = detector.merge_nearby_candidates(cands)
    final = detector.refine_candidates(coarse, a.video, fps, duration)
    detail["refine_s"] = pc() - t
    detail["cuts"] = len(final)
else:
    cap = cv2.VideoCapture(str(a.video))
    fps = cap.get(cv2.CAP_PROP_FPS)
    read = prep = 0.0
    n = idx = sampled = 0
    nxt = 0.0
    while True:
        s = pc()
        ok, frame = cap.read()
        read += pc() - s
        if not ok:
            break
        ts = idx / fps
        idx += 1
        if ts + 1e-6 < nxt:
            continue
        s = pc()
        get_histogram(frame)
        cv2.cvtColor(cv2.resize(frame, (224, 224), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2RGB)
        prep += pc() - s
        sampled += 1
        nxt += INTERVAL
    cap.release()
    detail |= {"decode_read_s": read, "sample_prep_s": prep, "frames_read": idx, "frames_sampled": sampled}
total = pc() - t_stage
args = {"scene_split": {"start_ms": round((t_stage - T0) * 1000), "end_ms": round((pc() - T0) * 1000),
                        "elapsed_ms": round(total * 1000)}}
a.out.parent.mkdir(parents=True, exist_ok=True)
a.out.write_text(json.dumps({
    "performance": {"scope": f"wrap_scene_split mode={a.mode}", "elapsed_ms": round((pc() - T0) * 1000), "stages": args},
    "stage_detail_s": {k: round(v, 3) if isinstance(v, float) else v for k, v in detail.items()},
    "rss_peak_mib": round(rss_mib(), 1)}, indent=2), encoding="utf-8")
print("done", a.mode, round(total, 2), "s")
