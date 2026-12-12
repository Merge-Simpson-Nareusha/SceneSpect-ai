#!/usr/bin/env python3
"""검증용 한글 화면 자막 합성 영상. 음성 없음. 실영상 데이터셋이 아니다."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--large", action="store_true", help="4K raw AVI, 약 0.995GB, 8초")
    parser.add_argument("--font", type=Path, default=Path("/System/Library/Fonts/AppleSDGothicNeo.ttc"))
    args = parser.parse_args()
    if args.output.exists():
        parser.error("기존 영상은 덮어쓰지 않습니다. 새 파일명을 지정하세요.")
    if not args.font.is_file():
        parser.error("한글 폰트 파일을 --font로 지정하세요.")
    import cv2
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont

    width, height = (3840, 2160) if args.large else (960, 540)
    # 4K I420 rawvideo 80프레임 ≈ 995MB. 영상 길이는 8초이며 압축 실영상 대체가 아니다.
    duration = 8 if args.large else 4
    scale = width / 960
    cases = [dict(start=0, end=duration * .375, text="오늘은 날씨가 조아요", corrected_text="오늘은 날씨가 좋아요"),
             dict(start=duration * .375, end=duration * .75, text="내일 학교에 갈께요", corrected_text="내일 학교에 갈게요")]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    codec = 0 if args.large else cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(args.output), codec, 10, (width, height))
    if not writer.isOpened():
        raise RuntimeError("영상 인코더를 열지 못했습니다. large 모드는 .avi 확장자가 필요합니다.")
    font = ImageFont.truetype(str(args.font), round(52 * scale))
    try:
        for index in range(duration * 10):
            timestamp = index / 10
            text = next((case["text"] for case in cases if case["start"] <= timestamp < case["end"]), "")
            image = Image.new("RGB", (width, height), (30, 45, 60))
            draw = ImageDraw.Draw(image)
            if text:
                draw.rectangle((0, round(400 * scale), width, height), fill="black")
                draw.text((width // 2, round(460 * scale)), text, font=font, anchor="mm", fill="white")
            writer.write(cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR))
    finally:
        writer.release()
    labels = args.output.with_suffix(".labels.json")
    labels.write_text(json.dumps(cases, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"합성 영상: {args.output} / {args.output.stat().st_size:,} bytes / {duration}초", flush=True)
    print(f"정답 라벨: {labels}", flush=True)


if __name__ == "__main__":
    main()
