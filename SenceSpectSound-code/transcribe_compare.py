#!/usr/bin/env python3
"""실행 진입점. 설정은 config.py에서 변경합니다."""

import argparse

from bootstrap import ensure_runtime
from vad import analyze_vad

from audio import extract_audio
from environment import record_environment
from whisper_transcriber import transcribe_whisper
from qwen_transcriber import transcribe_qwen
from report import create_report

from config import (
    OUT,
    RUN,
    START,
    VIDEO_URL,
)


def main():
    """선택한 단계를 순서대로 실행합니다. 기본값은 전체 과정입니다."""
    parser = argparse.ArgumentParser(description="유튜브 음성 전사 3종 비교")
    parser.add_argument(
        "--stage",
        choices=["all", "prepare", "vad", "whisper", "qwen", "report"],
        default="all",
    )
    args = parser.parse_args()
    ensure_runtime(require_ffmpeg=args.stage in ("all", "prepare"))

    RUN.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)

    print(f"분석 URL: {VIDEO_URL}")
    print(f"영상 시작 위치: {START:.3f}초")
    print(f"결과 폴더: {OUT}")

    if args.stage in ("all", "prepare"):
        record_environment()
        extract_audio()
    if args.stage == "vad":
        analyze_vad()
    if args.stage in ("all", "whisper"):
        transcribe_whisper()
    if args.stage in ("all", "qwen"):
        transcribe_qwen()
    if args.stage in ("all", "report"):
        create_report()


if __name__ == "__main__":
    main()
