"""다른 Python 코드에서 호출하는 진입점. HTTP 서버나 DB를 만들지 않는다."""
import importlib.metadata
import json
import math
from pathlib import Path
import platform
import time

from .config import SpellcheckConfig
from .extractor import extract_subtitles
from .spellcheck import KoreanSpellChecker, proofread_result
from .subtitle_export import save_result


def load_subtitles(path):
    result = json.loads(Path(path).expanduser().read_text(encoding="utf-8"))
    if not isinstance(result, dict) or not isinstance(result.get("segments"), list):
        raise ValueError("OCR 결과 JSON에는 segments 배열이 필요합니다.")
    previous_end = 0
    for row in result["segments"]:
        if not isinstance(row, dict) or not isinstance(row.get("text"), str):
            raise ValueError("각 자막에는 문자열 text가 필요합니다.")
        start, end = row.get("start"), row.get("end")
        if (type(start) not in (int, float) or type(end) not in (int, float)
                or not math.isfinite(start) or not math.isfinite(end)
                or start < previous_end or end <= start):
            raise ValueError("자막 start/end는 겹치지 않는 초 단위 숫자여야 합니다.")
        confidence = row.get("ocr_confidence")
        if confidence is not None and (type(confidence) not in (int, float)
                                       or not math.isfinite(confidence) or not 0 <= confidence <= 1):
            raise ValueError("ocr_confidence는 0~1 범위여야 합니다.")
        previous_end = end
    return result


def proofread_video(input_path=None, output_dir=None, *, subtitles_json=None,
                    ocr_config=None, spellcheck_config=None, start=0.0, end=None,
                    ocr_only=False, on_sample=None, on_result=None, spellcheck_backend="et5"):
    if (input_path is None) == (subtitles_json is None):
        raise ValueError("영상 파일 또는 저장된 OCR JSON 중 하나를 입력하세요.")
    if spellcheck_backend not in {"et5", "gemini"}:
        raise ValueError("검수 방식은 et5 또는 gemini여야 합니다.")
    started = time.perf_counter()
    result = (load_subtitles(subtitles_json) if subtitles_json is not None else
              extract_subtitles(input_path, ocr_config, start=start, end=end, on_sample=on_sample))
    ocr_seconds = time.perf_counter() - started
    result.update(proofreading=[], spellcheck={"status": "skipped" if ocr_only else "pending"})
    result["environment"] = {"python": platform.python_version()}
    for package in ("easyocr", "torch", "torchvision", "opencv-python-headless", "numpy",
                    "transformers", "sentencepiece", "pyobjc-framework-Vision"):
        try:
            result["environment"][package] = importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError:
            pass
    if output_dir is not None:
        output_dir = Path(output_dir).expanduser().resolve()
        save_result(result, output_dir)  # 교정 모델 실패 시에도 OCR 원문을 남긴다.
    check_started = time.perf_counter()
    if not ocr_only:
        if spellcheck_backend == "gemini":
            from .gemini import GeminiSpellChecker

            checker = GeminiSpellChecker()
        else:
            checker = KoreanSpellChecker(spellcheck_config or SpellcheckConfig())
        try:
            result = proofread_result(result, checker, on_result)
        except (ImportError, OSError, RuntimeError, ValueError) as error:
            result["spellcheck"] = {"status": "failed", "error": str(error),
                                    **checker.metadata, "auto_apply": False}
            if output_dir is not None:
                save_result(result, output_dir)
            raise RuntimeError("맞춤법 검수 실패. " + str(error)) from error
    result["performance"] = {"ocr_or_load_seconds": round(ocr_seconds, 3),
                             "spellcheck_seconds": round(time.perf_counter() - check_started, 3),
                             "total_seconds": round(time.perf_counter() - started, 3)}
    if output_dir is not None:
        save_result(result, output_dir)
    return result
