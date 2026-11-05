#!/usr/bin/env python3
"""기본 실행: videos/의 로컬 영상 전사(VAD) 후 LLM 분류."""
import argparse
from pathlib import Path
from analyze_violence import analyze_file, save_result
from violence_classifier.client import create_client

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, default=ROOT/'videos', help='로컬 영상 파일 또는 폴더')
    parser.add_argument('--transcript', type=Path, help='기존 JSON/TXT를 분류 (재전사 없음)')
    parser.add_argument('--no-vad', action='store_true', help='VAD 없이 전체 음성 전사 (기본은 VAD 사용)')
    args = parser.parse_args()
    client = create_client()  # 키 미설정은 모델 로딩 전에 확인
    if args.transcript:
        source = args.transcript.expanduser().resolve()
        analyze_file(source, source.with_name(source.stem+'_violence.json'), client)
        return
    from whisper_integration import transcribe_file, MEDIA_EXTENSIONS
    source = args.input.expanduser().resolve()
    if not source.exists():
        raise ValueError(f'입력 경로가 없습니다: {source}')
    files = [source] if source.is_file() else sorted(p for p in source.rglob('*') if p.is_file() and p.suffix.lower() in MEDIA_EXTENSIONS and not any(x.startswith('.') for x in p.relative_to(source).parts))
    if not files:
        raise ValueError('videos/에 영상 또는 음성 파일을 넣어 주세요.')
    for item in files:
        relative = Path(item.name) if source.is_file() else item.relative_to(source)
        dest = ROOT/'outputs'/relative.parent/(relative.name + '_results')
        # 같은 이름의 기존 파일을 덮어쓰지 않고, 전사 전에 폴더를 준비합니다.
        number = 1
        original_dest = dest
        while dest.exists() and not dest.is_dir():
            dest = original_dest.with_name(original_dest.name + f'_{number}')
            number += 1
        dest.mkdir(parents=True, exist_ok=True)
        print(f'전사 시작: {item}', flush=True)
        transcript = transcribe_file(item, dest, use_vad=not args.no_vad)
        data = dest/'transcript.json'
        save_result(data, {'text': transcript['text'], 'segments': transcript['segments']})
        analyze_file(data, dest/'violence.json', client)


if __name__ == '__main__':
    try:
        main()
    except (ValueError, RuntimeError, OSError, KeyError) as error:
        raise SystemExit(str(error)) from None
