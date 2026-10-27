#!/usr/bin/env python3
"""실행 진입점

videos/ 폴더(하위 폴더 포함)의 영상을 찾아 Whisper A/B로 전사함
"""

import argparse
import hashlib
from pathlib import Path
import shutil
import sys
import traceback

from .audio import extract_audio
from .config import MEDIA_EXTENSIONS, OUTPUT_DIR, VIDEO_DIR, WORK
from .utils import load_json, save_json


def check_requirements():
    """FFmpeg와 Python 패키지가 설치돼 있는지 확인함 (자동 설치는 하지 않음)"""
    for tool in ("ffmpeg", "ffprobe"):
        if shutil.which(tool) is None:
            raise SystemExit("FFmpeg가 필요함. macOS 설치: brew install ffmpeg")
    try:
        import faster_whisper  # noqa: F401
        import soundfile  # noqa: F401
    except ImportError:
        raise SystemExit("패키지가 없음. 먼저 실행: pip install -r requirements.txt")


def find_media(folder):
    """폴더 안의 영상·음성 파일을 하위 폴더까지 찾음 (숨김 파일 제외)"""
    found = []
    for path in folder.rglob("*"):
        rel = path.relative_to(folder)
        if any(part.startswith(".") for part in rel.parts):
            continue
        if path.is_file() and path.suffix.lower() in MEDIA_EXTENSIONS:
            found.append(path)
    return sorted(found)


def output_names(files, folder):
    """영상별 결과 폴더 이름을 정함

    기본은 확장자를 뺀 상대 경로이고, 이름이 겹치면(a.mp4, a.mov) 확장자를 붙임
    """
    groups = {}
    for path in files:
        groups.setdefault(path.relative_to(folder).with_suffix(""), []).append(path)
    names = {}
    for key, paths in groups.items():
        for path in paths:
            suffix = path.suffix.lstrip(".").lower()
            names[path] = key if len(paths) == 1 else key.with_name(f"{key.name}_{suffix}")
    return names


def source_fingerprint(path):
    """파일이 바뀌었는지 판단하기 위한 크기·수정 시각 기록"""
    stat = path.stat()
    return dict(path=str(path), size=stat.st_size, mtime_ns=stat.st_mtime_ns)


def main():
    parser = argparse.ArgumentParser(description="로컬 영상 한국어 전사 (Whisper A/B)")
    parser.add_argument(
        "--input",
        type=Path,
        default=VIDEO_DIR,
        help="영상을 찾을 폴더 (기본값: videos/)",
    )
    parser.add_argument(
        "--methods",
        choices=["AB", "A", "B"],
        default="AB",
        help="A=Whisper, B=Whisper+VAD (기본값: 둘 다)",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="이미 결과가 있어도 다시 전사함",
    )
    args = parser.parse_args()
    check_requirements()

    from .whisper_transcriber import load_model, transcribe_whisper

    folder = args.input.expanduser().resolve()
    folder.mkdir(parents=True, exist_ok=True)
    files = find_media(folder)
    if not files:
        print(f"전사할 영상이 없음. 이 폴더에 영상(또는 영상 폴더)을 넣고 다시 실행: {folder}")
        return
    names = output_names(files, folder)
    keys = tuple(args.methods)

    print(f"입력 폴더: {folder}")
    print(f"찾은 파일: {len(files)}개")
    print(f"결과 폴더: {OUTPUT_DIR}")

    model = None
    failed = []
    for index, source in enumerate(files, 1):
        rel = source.relative_to(folder)
        print(f"\n===== ({index}/{len(files)}) {rel} =====", flush=True)
        out_dir = OUTPUT_DIR / names[source]
        run_dir = WORK / "audio" / hashlib.sha256(str(source).encode()).hexdigest()[:10]
        try:
            out_dir.mkdir(parents=True, exist_ok=True)
            run_dir.mkdir(parents=True, exist_ok=True)
            wav = run_dir / "audio.wav"

            # 같은 이름으로 내용이 다른 파일을 넣은 경우 이전 결과를 쓰지 않음
            fingerprint = source_fingerprint(source)
            fingerprint_path = out_dir / "source.json"
            changed = (
                fingerprint_path.is_file() and load_json(fingerprint_path) != fingerprint
            )
            done = all((out_dir / f"{k}.json").is_file() for k in keys)
            if done and not changed and not args.force:
                print("이미 결과가 있어 건너뜀 (다시 하려면 --force)", flush=True)
                continue
            if changed:
                print("원본 파일이 바뀌어 다시 처리함", flush=True)

            extract_audio(source, wav, out_dir)
            if model is None:
                print("Whisper 모델 불러오는 중 (최초 실행은 다운로드 시간이 걸림)", flush=True)
                model, load_seconds = load_model()
                print(f"모델 준비 완료: {load_seconds:.1f}초", flush=True)
            transcribe_whisper(model, wav, out_dir, keys)
            save_json(fingerprint_path, fingerprint)
            print(f"완료: {out_dir}", flush=True)
        except Exception as error:  # 한 파일이 실패해도 나머지는 계속 처리함
            traceback.print_exc()
            print(f"실패: {rel} ({error})", flush=True)
            failed.append(rel)

    print(f"\n전체 {len(files)}개 중 성공 {len(files) - len(failed)}개, 실패 {len(failed)}개")
    for rel in failed:
        print(f"  실패: {rel}")
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
