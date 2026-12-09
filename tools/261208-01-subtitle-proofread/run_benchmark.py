#!/usr/bin/env python3
"""화면 자막 검수 TC/CPU 측정 하네스. Fusion·DB·음성 모델은 실행하지 않는다."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import resource
import subprocess
import sys
import time
import unicodedata

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from subtitle_proofread.api import proofread_video
from subtitle_proofread.config import OCRConfig, SpellcheckConfig
from subtitle_proofread.utils import save_json


def digest(path):
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def normalized(text):
    # 문장부호만 제외한다. 띄어쓰기는 검수 대상이므로 유지한다.
    return "".join(c for c in unicodedata.normalize("NFC", text)
                   if not unicodedata.category(c).startswith("P")).strip()


def distance(left, right):
    previous = list(range(len(right) + 1))
    for i, a in enumerate(left, 1):
        current = [i]
        for j, b in enumerate(right, 1):
            current.append(min(current[-1] + 1, previous[j] + 1, previous[j-1] + (a != b)))
        previous = current
    return previous[-1]


def evaluate(result, labels):
    rows = []
    for expected in labels:
        overlaps = [(max(0, min(expected["end"], s["end"]) - max(expected["start"], s["start"])), i)
                    for i, s in enumerate(result["segments"])]
        overlap, index = max(overlaps, default=(0, -1))
        actual = result["segments"][index]["text"] if overlap > 0 else ""
        checked = result.get("proofreading", [])
        proposal = (checked[index].get("suggested_text") or actual) if overlap > 0 and checked else actual
        source, target = normalized(expected["text"]), normalized(expected["corrected_text"])
        rows.append(dict(start=expected["start"], end=expected["end"],
                         expected_ocr=expected["text"], actual_ocr=actual,
                         expected_corrected=expected["corrected_text"], actual_suggestion=proposal,
                         ocr_exact=normalized(actual) == source,
                         suggestion_exact=normalized(proposal) == target,
                         ocr_edits=distance(source, normalized(actual)), reference_chars=len(source)))
    count = len(rows)
    return dict(scope="provided_ground_truth_segments_only",
                normalization="NFC, punctuation ignored, spacing preserved",
                count=count, ocr_exact=sum(r["ocr_exact"] for r in rows),
                suggestion_exact=sum(r["suggestion_exact"] for r in rows),
                ocr_cer=(sum(r["ocr_edits"] for r in rows) / sum(r["reference_chars"] for r in rows)
                         if sum(r["reference_chars"] for r in rows) else None), rows=rows)


def report_text(measurement):
    m = measurement
    lines = [f"## {m['tag']}", "", f"측정 시각: {m['created_at']} (UTC)", "",
             "| 항목 | 실측값 |", "|---|---|",
             f"| 입력 | `{m['input']}` |", f"| 파일 크기 | {m['input_bytes']:,} bytes |",
             f"| SHA-256 | `{m['sha256']}` |", f"| 분석 범위 | {m['analyzed_start']}~{m['analyzed_end']}초 |",
             f"| 처리 시간 | {m['wall_seconds']:.3f}초 |", f"| CPU 사용 시간 | {m['cpu_seconds']:.3f}초 |",
             f"| 평균 CPU 사용률 | {m['cpu_percent_one_core']:.1f}% (1코어=100%) |",
             f"| 프로세스 최대 RSS | {m['peak_rss_mib']:.1f} MiB |",
             f"| 처리 시간 / 분석 영상 길이 | {m['rtf']:.3f} |",
             f"| OCR 관측 프레임 | {m['sample_count']}개 |", f"| 자막 구간 | {m['segment_count']}개 |",
             f"| 수정 제안 | {m['summary'].get('suggestions', 0)}개 |",
             f"| 검수 미완료 | {m['summary'].get('not_checked', 0)}개 |",
             f"| 플랫폼 | {m['platform']} / {m['machine']} |",
             f"| 모델·패키지 버전 | `{json.dumps(m['environment'], ensure_ascii=False)}` |", "",
             f"단계별 시간: `{json.dumps(m['stage_seconds'], ensure_ascii=False)}`", "",
             "모델 로딩을 포함한 새 프로세스 1회 측정. 가중치 다운로드·입력 해시 계산은 측정에서 제외.",
             "RSS는 프로세스 수명 중 최대값이며, CPU 스레드 설정은 CPU 코어 할당 제한이 아니다.",
             "파일 크기는 영상 길이를 대신하지 않는다. 합성 짧은 대용량 영상 결과를 장시간 실영상 성능으로 해석하지 않는다.", ""]
    metrics = m.get("evaluation")
    if metrics:
        lines.extend([f"정답 자막 {metrics['count']}개에 한정한 확인: OCR 문장 일치 {metrics['ocr_exact']}개, "
                      f"수정 제안 일치 {metrics['suggestion_exact']}개. 일반 정확도를 의미하지 않는다.", "",
                      "| 시간(초) | 화면 정답 | 실제 OCR | 교정 정답 | 실제 제안 |",
                      "|---|---|---|---|---|"])
        for r in metrics["rows"]:
            cells = [str(r["start"]) + "~" + str(r["end"]), r["expected_ocr"], r["actual_ocr"],
                     r["expected_corrected"], r["actual_suggestion"]]
            lines.append("| " + " | ".join(c.replace("|", "\\|").replace("\n", " / ") for c in cells) + " |")
        lines.extend(["", "평가 정규화: NFC·문장부호 제외·띄어쓰기 유지. 정답 구간과 가장 많이 겹친 출력 구간을 비교.", ""])
    else:
        lines.extend(["정답 라벨 미제공: 정확도·CER 계산 안 함.", ""])
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-check", action="store_true")
    parser.add_argument("--input", type=Path)
    parser.add_argument("--outdir", type=Path)
    parser.add_argument("--report", type=Path, help="Markdown 누적 기록 경로")
    parser.add_argument("--labels", type=Path, help="정답 배열: start,end,text,corrected_text")
    parser.add_argument("--tag", default="CPU 자막 검수")
    parser.add_argument("--start", type=float, default=0)
    parser.add_argument("--end", type=float)
    parser.add_argument("--interval", type=float, default=.5)
    parser.add_argument("--region", nargs=4, type=float, default=(0, .55, 1, 1))
    parser.add_argument("--threads", type=int, default=4)
    args = parser.parse_args()
    if args.self_check:
        return subprocess.call([sys.executable, "-m", "unittest", "subtitle_proofread.test_core",
                                "subtitle_proofread.test_spellcheck", "-v"], cwd=ROOT)
    if args.input is None or args.outdir is None:
        parser.error("--input과 --outdir가 필요합니다.")
    source, outdir = args.input.expanduser().resolve(), args.outdir.expanduser().resolve()
    if not source.is_file():
        parser.error(f"입력 파일 없음: {source}")
    if args.threads <= 0:
        parser.error("--threads는 양수여야 합니다.")
    source_hash = digest(source)
    before = resource.getrusage(resource.RUSAGE_SELF)
    started = time.perf_counter()
    import torch
    torch.set_num_threads(args.threads)
    result = proofread_video(source, outdir, start=args.start, end=args.end,
                            ocr_config=OCRConfig(interval=args.interval, region=tuple(args.region)),
                            spellcheck_config=SpellcheckConfig(cpu_threads=args.threads),
                            on_sample=lambda s: print(f"OCR {s['timestamp']:.1f}초", flush=True))
    wall = time.perf_counter() - started
    after = resource.getrusage(resource.RUSAGE_SELF)
    cpu = (after.ru_utime + after.ru_stime) - (before.ru_utime + before.ru_stime)
    duration = result["analyzed_end"] - result["analyzed_start"]
    memory_mib = after.ru_maxrss / (1024**2 if sys.platform == "darwin" else 1024)
    measurement = dict(tag=args.tag, created_at=datetime.now(timezone.utc).isoformat(),
                       input=str(source), input_bytes=source.stat().st_size, sha256=source_hash,
                       analyzed_start=result["analyzed_start"], analyzed_end=result["analyzed_end"],
                       wall_seconds=wall, cpu_seconds=cpu, cpu_percent_one_core=cpu / wall * 100,
                       peak_rss_mib=memory_mib, rtf=wall / duration, threads=args.threads,
                       sample_count=len(result["samples"]), segment_count=len(result["segments"]),
                       summary=result["spellcheck"]["summary"], environment=result["environment"],
                       stage_seconds=result["performance"], platform=platform.platform(), machine=platform.machine())
    if args.labels:
        labels = json.loads(args.labels.read_text(encoding="utf-8"))
        measurement["evaluation"] = evaluate(result, labels)
    save_json(outdir / "measurement.json", measurement)
    report = args.report or outdir / "CPU-RESULTS.md"
    report.parent.mkdir(parents=True, exist_ok=True)
    previous = report.read_text(encoding="utf-8") if report.exists() else "# 화면 자막 검수 CPU 실측\n\n"
    report.write_text(previous + report_text(measurement) + "\n", encoding="utf-8")
    print(f"CPU 측정 완료: {wall:.3f}초 / 보고서: {report}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
