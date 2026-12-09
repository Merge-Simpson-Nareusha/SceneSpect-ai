"""화면 영역은 (왼쪽, 위, 오른쪽, 아래)의 0~1 비율이다."""
from dataclasses import dataclass
import math


SPELLCHECK_MODEL = "j5ng/et5-typos-corrector"
SPELLCHECK_REVISION = "7248a6019107c181df36742a2e7b248676cbb0c7"
OCR_BACKENDS = ("auto", "apple-vision", "easyocr")


@dataclass(frozen=True)
class SpellcheckConfig:
    model: str = SPELLCHECK_MODEL
    revision: str = SPELLCHECK_REVISION
    max_input_tokens: int = 256
    max_new_tokens: int = 256
    cpu_threads: int = 4

    def __post_init__(self):
        if min(self.max_input_tokens, self.max_new_tokens, self.cpu_threads) <= 0:
            raise ValueError("교정 토큰 수와 CPU 스레드 수는 양수여야 합니다.")


@dataclass(frozen=True)
class OCRConfig:
    interval: float = 0.5
    region: tuple[float, float, float, float] = (0.0, 0.55, 1.0, 1.0)
    min_confidence: float = 0.35
    max_gap: float = 1.0
    min_text_height_ratio: float = 0.05
    backend: str = "auto"

    def __post_init__(self):
        if self.backend not in OCR_BACKENDS:
            raise ValueError("OCR 방식은 auto, apple-vision, easyocr 중 하나여야 합니다.")
        values = (self.interval, self.min_confidence, self.max_gap, self.min_text_height_ratio, *self.region)
        if not all(math.isfinite(v) for v in values):
            raise ValueError("설정에는 유한한 숫자만 사용할 수 있습니다.")
        if self.interval <= 0 or self.max_gap < self.interval:
            raise ValueError("interval은 양수, max-gap은 interval 이상이어야 합니다.")
        if not 0 <= self.min_confidence <= 1:
            raise ValueError("min-confidence는 0~1이어야 합니다.")
        if not 0 <= self.min_text_height_ratio <= 1:
            raise ValueError("min-text-height는 0~1이어야 합니다.")
        left, top, right, bottom = self.region
        if not (0 <= left < right <= 1 and 0 <= top < bottom <= 1):
            raise ValueError("region은 0~1 범위의 left top right bottom 순서입니다.")
