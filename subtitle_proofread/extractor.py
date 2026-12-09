"""영상 프레임 샘플링과 반복 자막 병합. 음성·DB·외부 LLM을 사용하지 않는다."""
import math
import os
from pathlib import Path

from .config import OCRConfig
from .ocr import SubtitleOCR, resolve_backend


def merge_samples(samples, interval, max_gap, duration):
    """같은 원문만 합친다. 띄어쓰기 차이도 검수 대상이므로 구분한다."""
    segments = []
    current = None
    for sample in samples:
        key = sample["text"]
        if not key.strip():
            continue
        timestamp = sample["timestamp"]
        if (current is not None and key == current["key"]
                and timestamp - current["last_seen"] <= max_gap + 1e-6):
            current["last_seen"] = timestamp
            current["end"] = min(duration, timestamp + interval)
            current["sample_count"] += 1
            confidence = sample.get("confidence")
            if confidence is not None:
                previous = current["ocr_confidence"]
                current["ocr_confidence"] = confidence if previous is None else min(previous, confidence)
            continue
        if current is not None:
            current["end"] = min(current["end"], timestamp)
            segments.append(current)
        current = dict(start=timestamp, end=min(duration, timestamp + interval),
                       text=sample["text"], sample_count=1, key=key, last_seen=timestamp,
                       ocr_confidence=sample.get("confidence"))
    if current is not None:
        segments.append(current)
    return [{k: v for k, v in s.items() if k not in {"key", "last_seen"}} for s in segments]


def extract_subtitles(video_path, config=None, *, cache_dir=None, start=0.0, end=None,
                      reader=None, on_sample=None):
    """원본 영상 기준 초 단위 시간과 OCR 원문을 반환한다.

    시간은 프레임 샘플링 기반 추정값이다. 고정 FPS 영상 기준이며,
    짧은 자막·가변 프레임 영상은 샘플 간격과 시간 오차를 확인해야 한다.
    reader 인자는 모델 없는 실행 경로 테스트에도 사용한다.
    """
    import cv2

    config = config or OCRConfig()
    source = Path(video_path).expanduser().resolve()
    if not source.is_file():
        raise FileNotFoundError(f"영상 파일을 찾을 수 없습니다: {source}")
    if not math.isfinite(start) or start < 0:
        raise ValueError("start는 0 이상의 유한한 초 단위 숫자여야 합니다.")
    if end is not None and (not math.isfinite(end) or end <= start):
        raise ValueError("end는 start보다 큰 유한한 초 단위 숫자여야 합니다.")
    capture = cv2.VideoCapture(str(source))
    try:
        if not capture.isOpened():
            raise ValueError(f"영상을 열 수 없습니다: {source}")
        fps = float(capture.get(cv2.CAP_PROP_FPS))
        if not math.isfinite(fps) or fps <= 0:
            raise ValueError("FPS를 확인할 수 없어 자막 시간을 계산할 수 없습니다.")
        ocr = None
        backend = "custom"
        if reader is None:
            backend = resolve_backend(config.backend)
            if backend == "apple-vision":
                from .apple_vision import AppleVisionOCR

                ocr = AppleVisionOCR(config.min_confidence)
            else:
                cache = cache_dir or os.environ.get("SUBTITLE_OCR_CACHE_DIR") or Path(__file__).resolve().parent / ".cache"
                ocr = SubtitleOCR(cache, config.min_confidence)
        samples = []
        frame_index = 0
        next_sample = start
        last_timestamp = None
        while True:
            timestamp = frame_index / fps
            if end is not None and timestamp >= end:
                break
            success, frame = capture.read()
            if not success:
                break
            frame_index += 1
            if timestamp + 1e-9 < next_sample:
                continue
            height, width = frame.shape[:2]
            left, top, right, bottom = config.region
            crop = frame[int(top * height):int(bottom * height),
                         int(left * width):int(right * width)]
            if not crop.size:
                raise ValueError("선택한 자막 영역이 비어 있습니다.")
            if ocr is None:
                text, confidence = reader(crop)
            else:
                # 박스 높이는 원본 프레임과 같은 픽셀 단위다. crop 크기에 따라 기준이 바뀌지 않는다.
                minimum_height = height * config.min_text_height_ratio
                text, confidence = ocr.read(crop, min_text_height=minimum_height)
            sample = dict(timestamp=round(timestamp, 6), text=text, confidence=confidence)
            samples.append(sample)
            last_timestamp = timestamp
            if on_sample:
                on_sample(sample)
            next_sample += config.interval
            # FPS보다 촘촘한 간격을 지정해도 같은 프레임을 중복 처리하지 않는다.
            if next_sample <= timestamp:
                next_sample = timestamp + config.interval
        if frame_index == 0:
            raise ValueError("영상 프레임을 읽지 못했습니다.")
        analyzed_end = min(frame_index / fps, end) if end is not None else frame_index / fps
        if last_timestamp is None:
            raise ValueError("선택한 시간 범위에 분석할 프레임이 없습니다.")
        return dict(
            source=str(source), fps=fps, analyzed_start=start, analyzed_end=analyzed_end,
            timing_method="frame_index / fps (sampled estimate)",
            interval=config.interval, region=list(config.region),
            min_confidence=config.min_confidence, max_gap=config.max_gap,
            min_text_height_ratio=config.min_text_height_ratio,
            ocr_backend=backend,
            ocr_revision=getattr(ocr, "revision", None),
            ocr_languages=getattr(ocr, "languages", ["ko", "en"] if backend == "easyocr" else None),
            samples=samples,
            segments=merge_samples(samples, config.interval, config.max_gap, analyzed_end),
        )
    finally:
        capture.release()
