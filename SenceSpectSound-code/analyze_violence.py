#!/usr/bin/env python3
"""전사 JSON/TXT -> LLM 폭력성 분류 -> 터미널 및 JSON/CSV 출력."""
import argparse
import csv
import json
import math
from pathlib import Path
import re
import time

from violence_classifier import classify_text
from violence_classifier.client import create_client

ROOT = Path(__file__).resolve().parent


def read_utterances(path):
    path = Path(path)
    if path.suffix.lower() == '.json':
        data = json.loads(path.read_text(encoding='utf-8'))
        segments = data['segments']
        result, pending = [], []
        previous_start = -1
        for i, s in enumerate(segments):
            if not isinstance(s['text'], str):
                raise ValueError('전사 text는 문자열이어야 합니다.')
            start, end = float(s['start']), float(s['end'])
            if not all(math.isfinite(t) for t in (start, end)) or not 0 <= start <= end or start < previous_start:
                raise ValueError('전사 시간 정보가 올바르지 않습니다.')
            previous_start = start
            pending.append({'start': start, 'end': end, 'text': s['text']})
            text = ''.join(x['text'] for x in pending)
            last = i == len(segments) - 1
            pause = not last and float(segments[i+1]['start']) - end >= .7
            if last or pause or re.search(r'[.!?。！？]\s*$', text) or len(text) >= 500:
                if text.strip():
                    result.append(dict(start=pending[0]['start'], end=end, text=text))
                pending = []
        return result
    if path.suffix.lower() == '.txt':
        # 타임스탬프 없는 TXT는 원래 줄을 유지. 시간을 추정하지 않음.
        return [dict(start=None, end=None, text=line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]
    raise ValueError('Whisper segments가 담긴 JSON 또는 TXT 파일을 지정하세요.')


def stamp(value):
    if value is None:
        return '시간 없음'
    ms = round(value * 1000)
    hours, ms = divmod(ms, 3600000)
    minutes, ms = divmod(ms, 60000)
    seconds, ms = divmod(ms, 1000)
    return f'{hours:02d}:{minutes:02d}:{seconds:02d}.{ms:03d}'


def save_result(path, result):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    temp.replace(path)


def analyze_file(source, output, client):
    source, output = Path(source).resolve(), Path(output).resolve()
    if source == output:
        raise ValueError('출력 경로로 입력 전사 파일을 덮어쓸 수 없습니다.')
    units = read_utterances(source)
    if not units:
        raise ValueError('분류할 전사문이 없습니다.')
    result = dict(source=str(source), model=client.model, completed=False, rows=[])
    begin = time.perf_counter()
    try:
        for i, unit in enumerate(units):
            prediction = classify_text(
                unit['text'], client,
                previous_text=units[i-1]['text'][-1500:] if i else '',
                next_text=units[i+1]['text'][:1500] if i+1 < len(units) else '')
            row = dict(unit, **prediction)
            result['rows'].append(row)
            print(f"[{stamp(row['start'])} ~ {stamp(row['end'])}] {row['type']} / 확인 필요: {row['review_required']}", flush=True)
            print(row['text'], flush=True)
            print(row['reason'], flush=True)
            save_result(output, result)
    except Exception:
        result['seconds'] = time.perf_counter() - begin
        save_result(output, result)
        raise
    result.update(completed=True, seconds=time.perf_counter()-begin,
                  flagged_count=sum(r['label'] for r in result['rows']),
                  review_count=sum(r['review_required'] for r in result['rows']),
                  usage=client.usage)
    save_result(output, result)
    with output.with_suffix('.csv').open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=['start','end','text','label','type','severity','reason','review_required'])
        writer.writeheader()
        writer.writerows(result['rows'])
    print(f"완료: 전체 {len(units)}개 / 폭력성 표시 {result['flagged_count']}개 / 확인 필요 {result['review_count']}개", flush=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('transcript', type=Path, help='기존 전사 JSON 또는 TXT')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    client = create_client()
    output = args.output or args.transcript.with_name(args.transcript.stem + '_violence.json')
    analyze_file(args.transcript, output, client)


if __name__ == '__main__':
    try:
        main()
    except (ValueError, RuntimeError, OSError, KeyError) as error:
        raise SystemExit(str(error)) from None
