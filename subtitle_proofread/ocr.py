"""실행 환경의 OCR 선택과 공통 자막 영역 처리."""
import math
from pathlib import Path
import sys


def resolve_backend(backend):
    if backend == "auto":
        return "apple-vision" if sys.platform == "darwin" else "easyocr"
    if backend == "apple-vision" and sys.platform != "darwin":
        raise ValueError("Apple Vision은 macOS에서 사용할 수 있습니다. --ocr-backend easyocr를 지정하세요.")
    return backend


def arrange_text(detections, min_confidence, *, min_text_height=0):
    """높이와 신뢰도를 통과한 OCR 박스를 자막 읽기 순서로 정렬한다."""
    boxes = []
    for points, text, confidence in detections:
        confidence = float(confidence)
        if not text.strip() or not math.isfinite(confidence) or confidence < min_confidence:
            continue
        xs, ys = zip(*points)
        top, bottom = min(ys), max(ys)
        height = bottom - top
        if height < min_text_height:
            continue
        boxes.append({"text": text, "confidence": confidence, "left": min(xs),
                      "center": (top + bottom) / 2, "height": height})
    lines = []
    for box in sorted(boxes, key=lambda item: item["center"]):
        if lines and abs(box["center"] - lines[-1][0]["center"]) <= max(
            1, min(box["height"], lines[-1][0]["height"]) * 0.5
        ):
            lines[-1].append(box)
        else:
            lines.append([box])
    text = "\n".join(" ".join(box["text"] for box in sorted(line, key=lambda b: b["left"]))
                     for line in lines)
    confidence = sum(b["confidence"] for b in boxes) / len(boxes) if boxes else None
    return text, confidence


class SubtitleOCR:
    def __init__(self, cache_dir, min_confidence=0.35):
        self.cache_dir = Path(cache_dir)
        self.min_confidence = min_confidence
        self.reader = None

    def read(self, image, *, min_text_height=0):
        if self.reader is None:
            import easyocr

            self.reader = easyocr.Reader(
                ["ko", "en"], gpu=False, verbose=False,
                model_storage_directory=str(self.cache_dir / "model"),
                user_network_directory=str(self.cache_dir / "user_network"),
            )
        detections = self.reader.readtext(image, detail=1, paragraph=False, canvas_size=1280)
        return arrange_text(detections, self.min_confidence, min_text_height=min_text_height)
