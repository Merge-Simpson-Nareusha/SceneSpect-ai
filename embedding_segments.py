import argparse
import json
from pathlib import Path

import cv2
import torch
from PIL import Image
from transformers import CLIPModel, CLIPProcessor
from transformers.utils import logging as hf_logging

hf_logging.set_verbosity_error()
hf_logging.disable_progress_bar()


MODEL_NAME = "openai/clip-vit-base-patch32"
BATCH_SIZE = 16

INTERVAL = 0.2                       # 1차 샘플링 간격(초)
CLIP_SIMILARITY_THRESHOLD = 0.88
HISTOGRAM_DISTANCE_THRESHOLD = 0.62
HISTOGRAM_MIN_DISTANCE = 0.15
MERGE_WINDOW = 0.35                  # 가까운 후보 병합 간격(초)
REFINE_WINDOW = 0.25                 # 2차 탐색 범위(초)
REFINE_HISTOGRAM_WEIGHT = 0.6
REFINE_PIXEL_WEIGHT = 0.4


def get_device():
    if torch.cuda.is_available():
        return torch.device("cuda")
    if hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
        return torch.device("mps")
    return torch.device("cpu")


def _histogram(frame):
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    hist = cv2.calcHist([hsv], [0, 1], None, [32, 32], [0, 180, 0, 256])
    cv2.normalize(hist, hist, alpha=1, norm_type=cv2.NORM_L1)
    return hist


def _open(video_path):
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise RuntimeError(f"영상을 열 수 없음: {video_path}")
    return cap


def _sample_frames(video_path):
    cap = _open(video_path)
    fps = cap.get(cv2.CAP_PROP_FPS)
    if fps <= 0:
        cap.release()
        raise RuntimeError(f"FPS 확인 불가: {video_path}")

    frames, hists, times = [], [], []
    next_time = 0.0
    index = 0

    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                break

            t = index / fps
            index += 1

            if t + 1e-6 < next_time:
                continue

            small = cv2.resize(frame, (224, 224), interpolation=cv2.INTER_AREA)
            frames.append(Image.fromarray(cv2.cvtColor(small, cv2.COLOR_BGR2RGB)))
            hists.append(_histogram(frame))
            times.append(t)
            next_time += INTERVAL
    finally:
        cap.release()

    # 메타데이터 프레임 수가 부정확한 파일 대응으로 실제 읽은 프레임 기준 길이 사용함
    duration = index / fps
    return frames, hists, times, fps, duration


def _find_candidates(embeddings, hists, times):
    candidates = []

    for i in range(1, len(times)):
        sim = torch.sum(embeddings[i - 1] * embeddings[i]).item()
        hist_dist = float(
            cv2.compareHist(hists[i - 1], hists[i], cv2.HISTCMP_BHATTACHARYYA)
        )

        clip_changed = sim < CLIP_SIMILARITY_THRESHOLD and hist_dist > HISTOGRAM_MIN_DISTANCE
        hist_changed = hist_dist > HISTOGRAM_DISTANCE_THRESHOLD
        if not (clip_changed or hist_changed):
            continue

        score = 0.6 * max(0.0, 1.0 - sim) + 0.4 * hist_dist
        candidates.append({"timestamp": times[i], "score": score})

    return candidates


def _merge(candidates):
    if not candidates:
        return []

    candidates = sorted(candidates, key=lambda c: c["timestamp"])
    merged, group = [], [candidates[0]]

    for c in candidates[1:]:
        if c["timestamp"] - group[-1]["timestamp"] <= MERGE_WINDOW:
            group.append(c)
        else:
            merged.append(max(group, key=lambda x: x["score"]))
            group = [c]

    merged.append(max(group, key=lambda x: x["score"]))
    return merged


def _refine(video_path, candidates, fps, duration):
    if not candidates:
        return []

    cap = _open(video_path)
    refined = []

    try:
        for c in candidates:
            start = max(0, int(round((c["timestamp"] - REFINE_WINDOW) * fps)))
            end = int(round(min(duration, c["timestamp"] + REFINE_WINDOW) * fps))
            cap.set(cv2.CAP_PROP_POS_FRAMES, start)

            prev_gray, prev_hist = None, None
            best_time, best_score = c["timestamp"], -1.0

            for frame_index in range(start, end + 1):
                ok, frame = cap.read()
                if not ok:
                    break

                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                hist = _histogram(frame)

                if prev_gray is not None:
                    hist_dist = float(
                        cv2.compareHist(prev_hist, hist, cv2.HISTCMP_BHATTACHARYYA)
                    )
                    pixel_diff = float(cv2.absdiff(prev_gray, gray).mean() / 255.0)
                    score = (
                        REFINE_HISTOGRAM_WEIGHT * hist_dist
                        + REFINE_PIXEL_WEIGHT * pixel_diff
                    )
                    if score > best_score:
                        best_score = score
                        best_time = frame_index / fps

                prev_gray, prev_hist = gray, hist

            refined.append({"timestamp": best_time, "score": c["score"]})
    finally:
        cap.release()

    return refined


def to_segments(cuts, duration):
    # 전환 시점 기준으로 [start, end) 구간 리스트 생성함
    bounds = [0.0] + [t for t in cuts if 0.0 < t < duration] + [duration]
    return [
        {"start": round(s, 3), "end": round(e, 3)}
        for s, e in zip(bounds[:-1], bounds[1:])
        if e > s
    ]


class SceneDetector:
    """CLIP 모델을 한 번만 로드해 여러 영상에 재사용함"""

    def __init__(self, device=None, model=None, processor=None):
        self.device = torch.device(device) if device else get_device()
        self.processor = processor or CLIPProcessor.from_pretrained(MODEL_NAME)
        self.model = (model or CLIPModel.from_pretrained(MODEL_NAME)).to(self.device)
        self.model.eval()

    @torch.inference_mode()
    def _embed(self, frames):
        out = []
        for i in range(0, len(frames), BATCH_SIZE):
            inputs = self.processor(images=frames[i:i + BATCH_SIZE], return_tensors="pt")
            feats = self.model.get_image_features(
                pixel_values=inputs["pixel_values"].to(self.device)
            )

            # transformers 버전별 반환 형태 대응
            if hasattr(feats, "image_embeds"):
                feats = feats.image_embeds
            elif hasattr(feats, "pooler_output"):
                feats = feats.pooler_output
            elif isinstance(feats, tuple):
                feats = feats[0]

            out.append(torch.nn.functional.normalize(feats.float(), dim=-1).cpu())
        return torch.cat(out, dim=0)

    def detect(self, video_path):
        video_path = Path(video_path).expanduser().resolve()
        if not video_path.is_file():
            raise FileNotFoundError(f"영상 파일 없음: {video_path}")

        frames, hists, times, fps, duration = _sample_frames(video_path)

        cuts = []
        if len(frames) >= 2:
            embeddings = self._embed(frames)
            del frames
            coarse = _merge(_find_candidates(embeddings, hists, times))
            cuts = [round(c["timestamp"], 3) for c in _merge(_refine(video_path, coarse, fps, duration))]

        return {
            "video": str(video_path),
            "duration": round(duration, 3),
            "fps": round(fps, 3),
            "cuts": cuts,
            "segments": to_segments(cuts, duration),
        }


_default_detector = None


def detect_scene_changes(video_path):
    # 다른 모듈에서 바로 호출용, 모델은 첫 호출 시 한 번만 로드함
    global _default_detector
    if _default_detector is None:
        _default_detector = SceneDetector()
    return _default_detector.detect(video_path)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("video", help="로컬 영상 파일 경로")
    parser.add_argument("-o", "--output", help="결과 JSON 저장 경로")
    args = parser.parse_args()

    result = detect_scene_changes(args.video)
    text = json.dumps(result, ensure_ascii=False, indent=2)

    if args.output:
        out = Path(args.output).expanduser().resolve()
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
    else:
        print(text)


if __name__ == "__main__":
    main()