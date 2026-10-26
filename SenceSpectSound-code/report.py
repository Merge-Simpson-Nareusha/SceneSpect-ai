"""출처와 전체 원문·전체 코드를 포함한 Notion용 보고서."""

import hashlib
import itertools
import json
from pathlib import Path
import re

from utils import format_timestamp, load_json, save_json
from report_export import normalize_table_breaks, write_html_report
from comparison import (
    build_comparison_rows,
    calculate_similarity,
    format_table_cell,
    get_difference_summary,
    get_text_differences,
    normalize_text,
)

from config import (
    NAMES,
    OUT,
    ROOT,
    START,
    VIDEO_URL,
    WORK,
)


def get_source_code_lines():
    """기능별로 나눈 모든 Python 파일을 보고서에 생략 없이 싣습니다."""
    filenames = (
        "config.py",
        "bootstrap.py",
        "vad.py",
        "transcript_export.py",
        "utils.py",
        "environment.py",
        "audio.py",
        "whisper_transcriber.py",
        "qwen_transcriber.py",
        "comparison.py",
        "report.py",
        "report_export.py",
        "transcribe_compare.py",
    )
    lines = []
    for filename in filenames:
        path = ROOT / filename
        lines.extend(
            [
                f"#### {filename}",
                "",
                "```python",
                path.read_text(encoding="utf-8"),
                "```",
                "",
            ]
        )
    return lines


def write_markdown_reports(lines, audio, results):
    """본문 1~7절과 전체 비교표를 Markdown·HTML 두 형식으로 저장합니다."""
    document = normalize_table_breaks("\n".join(lines))
    section = re.search(
        r"^## 5\. 전사 결과 비교표\n.*?(?=^## 6\. 분석 결과)",
        document,
        flags=re.MULTILINE | re.DOTALL,
    )
    if section is None:
        raise RuntimeError("보고서에서 비교표 부분을 찾을 수 없습니다.")
    table = section.group()[section.group().index("| 시간 구간") :].strip()
    source = (
        f"출처: [{audio['title']}]({audio.get('url', VIDEO_URL)})  \n"
        f"채널: **{audio['channel']}** · YouTube  \n"
        f"분석 시작: 영상 {format_timestamp(audio['start'])}"
    )
    explanation = (
        "시간은 별도 열에 표시하고 전사 셀은 원문만 표시한다. 모델별 원래 시간 기록은 본문의 원본 세그먼트·토큰 기록에 보존했다. "
        "문장을 경계에서 잘라 중복 배치하지 않았다. ‘—’는 이 행에 배정된 문장이 없다는 뜻이며 누락 확정이 아니다. "
        "문장 경계 차이로 행 시간이 겹칠 수 있다. Qwen 시간은 ForcedAligner의 추정값이다. "
        "Notion에는 HTML 파일을 브라우저에서 연 뒤 표시된 표를 복사한다."
    )
    comparison_document = (
        "# 전체 전사 비교표 — 세 방식\n\n"
        + source
        + "\n\n"
        + explanation
        + "\n\n"
        + table
        + "\n"
    )
    summary = ["| 방식 | 전사 및 정렬 시간 |", "|---|---:|"]
    summary += [
        f"| {NAMES[key]} | {result['transcribe_seconds']:.3f}초 |"
        for key, result in results.items()
    ]
    title = document.splitlines()[0]
    document = (
        title
        + "\n\n"
        + source
        + "\n\n"
        + "\n".join(summary)
        + "\n"
        + document[len(title) :]
    )
    for filename, content, label in (
        ("notion_report", document, "YouTube 한국어 음성 전사 3종 비교 실험"),
        ("전체_전사_비교표", comparison_document, "전체 전사 비교표 — 세 방식"),
    ):
        path = OUT / (filename + ".md")
        content = normalize_table_breaks(content)
        path.write_text(content, encoding="utf-8")
        print(f"Markdown 저장: {path}", flush=True)
        write_html_report(content, OUT / (filename + ".html"), label)


def create_report():
    """실제 결과와 전체 코드·전사 원문을 Notion용 Markdown으로 저장합니다."""
    required = ("environment.json", "audio_metadata.json", "A.json", "B.json", "C.json")
    missing = [name for name in required if not (OUT / name).is_file()]
    if missing:
        raise FileNotFoundError(
            "보고서에 필요한 결과가 없습니다: "
            + ", ".join(missing)
            + ". 먼저 python3 transcribe_compare.py를 실행하세요."
        )
    env = load_json(OUT / "environment.json")
    audio = load_json(OUT / "audio_metadata.json")
    results = {key: load_json(OUT / f"{key}.json") for key in NAMES}
    rows = build_comparison_rows(results)
    revision_path = OUT / "model_revisions.json"
    revisions = load_json(revision_path) if revision_path.exists() else {}
    for root in (WORK / "models", WORK / "hf-cache" / "hub"):
        for ref in root.glob("models--*/refs/main"):
            revisions[ref.parts[-3]] = ref.read_text().strip()
    import faster_whisper

    for asset in (Path(faster_whisper.__file__).parent / "assets").glob("*.onnx"):
        revisions[asset.name] = dict(
            sha256=hashlib.sha256(asset.read_bytes()).hexdigest(),
            bytes=asset.stat().st_size,
        )
    save_json(OUT / "model_revisions.json", revisions)
    script_path = Path("transcribe_compare.py")
    lines = [
        "# YouTube 한국어 음성 전사 3종 비교 실험",
        "",
        "## 1. 실험 목적",
        "",
        "동일한 음성에서 Whisper medium, Qwen3-ASR 1.7B, Whisper medium + Silero VAD의 출력과 처리 시간을 비교한다. 전체 영상의 정답 전사문이 없어 전체 영상 정확도·WER·CER는 계산하지 않는다. 사용자가 부분 정답을 제공한 경우 해당 구간에 한해 별도로 평가한다.",
        "",
        "## 2. 실험 환경",
        "",
        f"- 환경 기록 시각: {env.get('recorded_at', '환경 파일 참조')}",
        f"- 영상: [{audio['title']}]({VIDEO_URL}) / {audio['channel']}",
        f"- 전체 길이: {audio['duration']}초. 분석: 영상 {START}초부터 끝까지, PCM 실측 {audio['audio_duration']:.6f}초.",
        f"- Python: {env['python']}",
        f"- OS: {env['platform']}; CPU: {env['cpu']}; RAM: {env['ram_bytes']} bytes",
        f"- MPS built/available: {env['mps_built']}/{env['mps_available']}",
        f"- FFmpeg: {env['ffmpeg']}",
        f"- 공통 음성: mono / 16 kHz / {audio['subtype']}; SHA-256: `{audio['audio_sha256']}`",
        "",
        "### 실제 모델 리비전과 VAD 파일",
        "",
        "```json",
        json.dumps(revisions, ensure_ascii=False, indent=2),
        "```",
        "",
        "### 실제 설치 버전",
        "",
        "```text",
        *[f"{k}=={v}" for k, v in sorted(env["packages"].items())],
        "```",
        "",
        "### 실행 설정",
        "",
        "```json",
        json.dumps(
            {
                k: {
                    n: v
                    for n, v in r.items()
                    if n
                    not in (
                        "segments",
                        "words",
                        "text",
                        "raw_decoded_chunks",
                        "chunk_texts",
                        "vad_spans",
                    )
                }
                for k, r in results.items()
            },
            ensure_ascii=False,
            indent=2,
        ),
        "```",
        "",
        f"Whisper A/C는 같은 모델 인스턴스와 공통 디코딩 설정을 사용하며 C만 Silero VAD를 적용한다. 실제 VAD 설정은 {results['C']['vad_options']}이다. 침묵 대기 시간은 고정 길이 전사 분할이 아니며, 짧은 발화도 버리지 않는다. 기본 TXT/SRT는 C 결과다. VAD는 무음 환각을 줄이는 데 도움을 줄 수 있으나 인식 정확도 향상을 보장하지 않는다.",
        "",
        "Qwen은 원본 PCM 전체를 사용한다. Transformers backend, SDPA attention, batch size 1, max_new_tokens=4096, do_sample=False, 빈 context, Korean 고정이다. 16GB Mac 메모리에 맞춰 공식 라이브러리의 낮은 에너지 경계 탐색 함수로 약 60초 길이의 긴 청크를 만든다. 모든 원본 샘플을 순서대로 중복·누락 없이 포함하는지 검증하며, VAD로 음성을 제거하지 않는다. 실제 청크 길이·오프셋은 위 설정에 기록했다. 전사를 끝내고 ASR 모델을 해제한 뒤 ForcedAligner를 불러온다. 청크 경계에서 문맥이 제한될 수 있다. 문장부호를 포함한 반환 원문과 ForcedAligner 토큰은 구분해 보존한다. ForcedAligner는 주어진 텍스트의 시간을 추정하며, 그 텍스트가 음성의 정답임을 검증하는 모델은 아니다.",
        "",
        "## 3. 사용한 Python 코드",
        "",
        "기능별 전체 Python 코드다. config.py의 VIDEO_URL만 변경해 다른 영상에 적용할 수 있다. 시작 시간이 없으면 0초부터 분석한다. 작업 캐시와 결과는 URL별 폴더로 구분한다.",
        "",
        "```bash",
        f"python3 {script_path}",
        "```",
        "",
        *get_source_code_lines(),
        "주요 함수: get_start_seconds는 시작 시간 해석, extract_audio는 음성 추출, transcribe_whisper는 A/C 실행, transcribe_qwen은 B 전사·정렬, split_sentences/build_comparison_rows는 문장 비교, create_report는 보고서 작성이다.",
        "",
        "## 4. 모델별 전사 결과",
        "",
        "아래 시간은 모두 영상 기준(분석 음성 시간 + URL 시작 시간)이다. JSON에는 모델이 반환한 분석 음성 기준 시간을 그대로 보존했다. 원문을 교정·요약하지 않았다.",
    ]
    for key, r in results.items():
        lines += [
            "",
            f"### {key}. {NAMES[key]}",
            "",
            "#### 전체 반환 원문",
            "",
            "```text",
            r["text"],
            "```",
            "",
            "#### 원래 구간 또는 정렬 토큰",
            "",
            "```text",
        ]
        for s in r["words"] if key == "B" else r["segments"]:
            lines.append(
                f"[{format_timestamp(START + s['start'])} --> {format_timestamp(START + s['end'])}] {s['text']}"
            )
        lines += ["```"]
        if key == "B":
            lines += [
                "",
                "#### 청크별 디코더 반환 문자열",
                "",
                "```json",
                json.dumps(r["raw_decoded_chunks"], ensure_ascii=False, indent=2),
                "```",
            ]
    lines += [
        "",
        "## 5. 전사 결과 비교표",
        "",
        "Whisper A를 기준으로 문장/발화 단위를 묶고, B/C의 완전한 문장을 시간 겹침이 가장 큰 행에 한 번만 배정했다. 문장이 행 경계에 걸쳐도 분할·중복하지 않았다. 시간 열에는 행의 전체 범위를 표시하고 모델별 원래 시작·종료 시간은 원본 기록에 보존한다. 행 시간은 포함된 문장들의 범위이므로 이웃 행과 겹칠 수 있다. 빈 셀은 문장 배치 결과이며 누락 확정이 아니다. Whisper의 원래 세그먼트는 4절에서 별도로 보존했다. 문장 경계는 자동 추정이다. Whisper는 원래 세그먼트의 종결 표현·휴지를 사용하고, Qwen은 문장부호와 정렬 토큰 사이 0.65초 이상의 휴지를 원래 어절 경계에서 사용한다. 목록의 ‘좋아요’ 같은 단어를 종결어미로 잘라내지 않는다.",
        "",
        "| 시간 구간 | Whisper | Qwen3-ASR | Whisper+VAD | 차이점 |",
        "|---|---|---|---|---|",
    ]
    identical = []
    for row in rows:
        items = [s for k in NAMES for s in row[k]]
        begin, end = min(s["start"] for s in items), max(s["end"] for s in items)
        texts = {k: "".join(s["text"] for s in row[k]) for k in NAMES}
        if (
            all(normalize_text(t) for t in texts.values())
            and len({normalize_text(t) for t in texts.values()}) == 1
        ):
            note = "세 모델 정규화 텍스트 일치"
            identical.append(dict(start=begin, end=end, text=texts["A"]))
        else:
            note = get_difference_summary(row)
        lines.append(
            f"| {format_timestamp(START + begin)}–{format_timestamp(START + end)} | {format_table_cell(row['A'])} | {format_table_cell(row['B'])} | {format_table_cell(row['C'])} | {note} |"
        )
    metrics = {
        f"{a}/{b}": calculate_similarity(results[a]["text"], results[b]["text"])
        for a, b in itertools.combinations(NAMES, 2)
    }
    save_json(OUT / "metrics.json", dict(similarity=metrics, identical_rows=identical))
    lines += [
        "",
        "## 6. 분석 결과",
        "",
        "### 모델 간 텍스트 유사도",
        "",
        "NFKC 정규화 후 공백·문장부호를 제거하고 영문을 소문자로 바꾼 전체 문자열을 비교했다. difflib SequenceMatcher(autojunk=False)의 양방향 일치 비율 평균 × 100이다. 정확도나 의미 유사도가 아니며, 원문은 변경하지 않는다.",
        "",
        "| 모델 쌍 | 문자 배열 유사도 |",
        "|---|---:|",
        *[f"| {k} | {v:.2f}% |" for k, v in metrics.items()],
        "",
        "### 동일하게 인식한 문장",
        "",
    ]
    lines += [
        f"- [{format_timestamp(START + s['start'])}–{format_timestamp(START + s['end'])}] {s['text']}"
        for s in identical
    ] or [
        "세 모델이 한 행에서 완전히 일치한 정규화 문장은 없다. 문장 분할과 배치도 영향을 준다."
    ]
    lines += [
        "",
        "### 처리 시간",
        "",
        "| 방식 | 전사 및 필요한 정렬(초) | 별도 모델 로딩·최초 다운로드(초) | 실시간 배율 RTF |",
        "|---|---:|---:|---:|",
    ]
    for k, r in results.items():
        elapsed = r["transcribe_seconds"]
        lines.append(
            f"| {k}: {NAMES[k]} | {elapsed:.3f} | {r['load_download_seconds']:.3f} | {elapsed / audio['audio_duration']:.3f} |"
        )
    b = results["B"]
    c = results["C"]
    lines += [
        "",
        f"B 내부 ASR: {b['asr_seconds']:.3f}초; ForcedAligner: {b['alignment_seconds']:.3f}초. B 전사 시간은 두 처리 구간 시간의 합이며, 전처리·체크포인트 저장·터미널 출력도 포함한다. 모델 교체·메모리 해제 시간은 제외한다. 최종 B는 CPU 실행이다.",
        "",
        "모델 로딩 시간에는 캐시 상태에 따라 최초 다운로드가 포함될 수 있다. 서로 다른 캐시 상태의 로딩 시간을 모델 자체의 속도로 직접 비교하지 않는다.",
        "",
        "설치·유튜브 다운로드·PCM 변환은 전사 시간에서 제외했다. Whisper는 지연 generator를 끝까지 소비한 시간을 측정했다. A 실행 후 같은 모델로 C를 실행하므로 C에는 캐시/워밍업 이점이 있을 수 있다. A/C 로딩 시간은 공유 로딩 한 번을 표시한 것이며 두 번 소요됐다는 뜻이 아니다. 각 방식 1회 측정이고 장치·정밀도도 다르므로 모델 자체의 속도 우열로 일반화할 수 없다.",
        "",
        "### VAD 영향",
        "",
        f"- 입력 {audio['audio_duration']:.3f}초 → VAD 후 {c['duration_after_vad']:.3f}초; 차이 {audio['audio_duration'] - c['duration_after_vad']:.3f}초.",
        f"- A {len(results['A']['segments'])}개 / C {len(c['segments'])}개 원래 Whisper 세그먼트. VAD 감지 구간 {len(c['vad_spans'])}개.",
        "- 감지 구간은 음성 존재 확률에 의한 추정이다. 제외된 시간이 모두 무음이거나, VAD가 항상 인식을 개선한다고 단정하지 않는다.",
        "",
        "### 단어 차이·누락 후보·환각 검토",
        "",
        "비교표의 모든 차이는 실제 출력에서 자동 추출한 것이다. ∅는 비교 텍스트에 대응 어절이 없다는 의미이며, 발화 누락의 증거로 단독 사용하지 않는다. 문장 경계·띄어쓰기·문장부호·정렬 오차가 영향을 준다. 환각 여부는 원음 청취와 대조해야 하며 모델 간 불일치만으로 확정하지 않는다.",
    ]
    differences = []
    for row in rows:
        reference = "".join(item["text"] for item in row["A"])
        for key in ("B", "C"):
            other = "".join(item["text"] for item in row[key])
            if (
                not reference
                or not other
                or normalize_text(reference) == normalize_text(other)
            ):
                continue
            for before, after in get_text_differences(reference, other):
                items = row["A"] + row[key]
                begin = min(item["start"] for item in items)
                end = max(item["end"] for item in items)

                def cell(text):
                    return text.replace("|", "\\|").replace("\n", " ")

                differences.append(
                    f"| {format_timestamp(START + begin)}–{format_timestamp(START + end)} | A/{key} | {cell(before)} | {cell(after)} |"
                )
    lines += [
        "",
        "### 실제 출력의 어절 차이 인용",
        "",
        "같은 비교 행의 Whisper A와 B/C를 어절 단위로 비교해 각 쌍에서 최대 3개 차이를 인용했다. "
        "원문 인용이며 오인식 판정이 아니다. 문장 배치·띄어쓰기·문장부호도 영향을 준다. 전체 전사문은 생략하지 않았다.",
        "",
        "| 시간 구간 | 비교 | Whisper A 인용 | 비교 모델 인용 |",
        "|---|---|---|---|",
        *differences,
    ]
    reference_path = OUT / "정답_대조_보고서.md"
    if reference_path.is_file():
        evaluation_path = OUT / "reference_evaluation.json"
        evaluation = load_json(evaluation_path) if evaluation_path.is_file() else {}
        matches = all(
            evaluation.get("models", {}).get(key, {}).get("source_sha256")
            == hashlib.sha256((OUT / f"{key}.json").read_bytes()).hexdigest()
            for key in NAMES
        )
        if matches:
            reference_text = reference_path.read_text(encoding="utf-8")
            lines += ["", re.sub(r"^(#{1,3}) ", r"##\1 ", reference_text, flags=re.MULTILINE)]
        else:
            lines += ["", "부분 정답 평가의 입력 원본이 변경되어 기존 점수를 제외했다. 현재 A/B/C 결과로 정답 평가를 다시 계산해야 한다."]
    notes_path = OUT / "execution_notes.md"
    if notes_path.is_file():
        lines += ["", "### 이번 실행 검증 기록", "", notes_path.read_text(encoding="utf-8")]
    lines += [
        "",
        "## 7. 결론",
        "",
        f"이번 영상에서 A/C 문자 배열 유사도는 {metrics['A/C']:.2f}%, A/B는 {metrics['A/B']:.2f}%, B/C는 {metrics['B/C']:.2f}%였다. C 처리 시간은 A보다 {results['A']['transcribe_seconds'] - results['C']['transcribe_seconds']:.3f}초 짧았지만, 실행 순서와 시스템 부하를 포함한 1회 관측이다.",
        "",
        "같은 PCM으로 세 전사를 실제 실행했으며, 원문·모델 설정·환경·시간·문장 단위 비교를 보존했다. 이 영상의 단일 실행 결과로 일반적인 정확도 순위를 정할 수 없다. 전체 구간 오류율은 원음 청취, 전체 정답 전사문 작성 및 독립 검수 후에 평가해야 한다.",
        "",
        "### 참고한 공식 자료",
        "",
        "- [faster-whisper](https://github.com/SYSTRAN/faster-whisper)",
        "- [CTranslate2 하드웨어 지원](https://opennmt.net/CTranslate2/hardware_support.html)",
        "- [Qwen3-ASR](https://github.com/QwenLM/Qwen3-ASR)",
        "- [yt-dlp](https://github.com/yt-dlp/yt-dlp)",
        "",
    ]
    write_markdown_reports(lines, audio, results)
