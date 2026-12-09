"""실행: python -m subtitle_proofread --input 영상.mp4"""
import argparse
from pathlib import Path
import sys

from .api import proofread_video
from .config import OCR_BACKENDS, OCRConfig
from .ocr import resolve_backend
from .subtitle_export import display_subtitles, review_rows
from .utils import timestamp


def main():
    parser = argparse.ArgumentParser(description="화면 하단 자막 OCR·오탈자 검수 (음성 사용 안 함)")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--input", type=Path, help="로컬 영상 파일")
    source.add_argument("--subtitles-json", type=Path, help="저장된 OCR 결과를 다시 검수")
    parser.add_argument("--output", type=Path, help="결과 폴더 (기본 outputs/subtitle_proofread/영상이름)")
    parser.add_argument("--ocr-only", action="store_true", help="교정 없이 OCR 원문만 추출")
    parser.add_argument("--spellcheck-backend", choices=("gemini", "et5"), default="gemini",
                        help="교정 방식 (기본 Gemini JSON 부분 치환)")
    parser.add_argument("--ocr-backend", choices=OCR_BACKENDS, default="auto",
                        help="OCR 방식 (auto는 macOS에서 Apple Vision, 그 외 EasyOCR)")
    parser.add_argument("--interval", type=float, default=0.5, help="OCR 샘플 간격, 초")
    parser.add_argument("--region", type=float, nargs=4, default=(0, 0.55, 1, 1),
                        metavar=("LEFT", "TOP", "RIGHT", "BOTTOM"), help="자막 영역, 0~1 비율")
    parser.add_argument("--min-confidence", type=float, default=0.35)
    parser.add_argument("--min-text-height", type=float, default=OCRConfig.min_text_height_ratio,
                        help="자막 박스 최소 높이 (원본 화면 높이 비율, 0이면 높이 제한 없음)")
    parser.add_argument("--max-gap", type=float, default=1.0, help="같은 자막을 합치는 최대 관측 간격, 초")
    parser.add_argument("--start", type=float, default=0.0, help="분석 시작 초")
    parser.add_argument("--end", type=float, help="분석 종료 초, 생략하면 영상 끝")
    args = parser.parse_args()
    if args.subtitles_json and (args.start != 0 or args.end is not None):
        parser.error("저장된 OCR JSON의 시간 범위는 변경할 수 없습니다.")
    sampled = 0

    def progress(sample):
        nonlocal sampled
        sampled += 1
        if sampled % 20 == 0:
            print(f"[진행 {timestamp(sample['timestamp'])}] {sampled}개 프레임 분석", flush=True)

    def show_check(row):
        original = " / ".join(row["text"].splitlines())
        corrected = " / ".join(row["suggested_text"].splitlines())
        print(
            f"\n시간: {timestamp(row['start'])} ~ {timestamp(row['end'])}\n"
            f"원본: {original}\n"
            f"수정본: {corrected}",
            flush=True,
        )

    try:
        config = OCRConfig(interval=args.interval, region=tuple(args.region),
                           min_confidence=args.min_confidence, max_gap=args.max_gap,
                           min_text_height_ratio=args.min_text_height, backend=args.ocr_backend)
        name = args.input.stem if args.input else args.subtitles_json.parent.name
        destination = (args.output or Path("outputs/subtitle_proofread") / name).expanduser().resolve()
        engine = resolve_backend(config.backend) if args.input else "저장된 OCR 결과"
        print(f"화면 하단 자막 검수 시작 ({engine})", flush=True)
        result = proofread_video(
            args.input, destination, subtitles_json=args.subtitles_json, ocr_config=config,
            start=args.start, end=args.end, ocr_only=args.ocr_only, on_sample=progress,
            spellcheck_backend=args.spellcheck_backend,
        )
        subtitles = display_subtitles(result["segments"])
        if subtitles:
            print("\n추출한 자막 전체", flush=True)
            for segment in subtitles:
                print(f"[{timestamp(segment['start'])} ~ {timestamp(segment['end'])}] {segment['text']}", flush=True)
        suggestions = review_rows(result["proofreading"])
        if suggestions:
            print("\n오탈자 수정 제안", flush=True)
        for row in suggestions:
            show_check(row)
        summary = result["spellcheck"].get("summary", {})
        print(f"완료: 자막 {len(result['segments'])}개 / 수정 제안 {len(suggestions)}개"
              f" / 문구 변경 보류 {summary.get('held_rewrites', 0)}개"
              f" / 띄어쓰기 불확실 {summary.get('spacing_uncertain', 0)}개"
              f" / 검수 미완료 {summary.get('not_checked', 0)}개 / 결과: {destination}")
        print("시간은 프레임 샘플링 기반 추정값입니다.")
        if not result["segments"]:
            print("읽힌 자막이 없습니다. --region과 --min-text-height를 확인하세요.")
        return 0
    except (ImportError, OSError, ValueError, RuntimeError) as error:
        print(f"오류: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
