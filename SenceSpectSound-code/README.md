# SenceSpectSound

유튜브 URL을 설정하고 터미널에서 실행하는 한국어 음성 전사 도구입니다. 동일한 음성을 Whisper medium, Qwen3-ASR 1.7B, Whisper medium + Silero VAD로 전사하고 처리 시간·원문·비교표를 저장합니다.

## 실행 방법

macOS Apple Silicon / Python 3.11 기준입니다. Homebrew가 설치된 환경에서 필요한 프로그램을 준비합니다.

```bash
brew install python@3.11 ffmpeg node
```

이 README와 Python 파일들이 있는 프로젝트 폴더를 터미널에서 엽니다. `config.py` 상단의 URL을 변경합니다.

```python
VIDEO_URL = "https://www.youtube.com/watch?v=영상ID"
```

실행합니다.

```bash
python3 transcribe_compare.py
```

Python 3.11을 확인하고 필요하면 `.venv`를 생성하여 `requirements.txt`의 패키지를 설치합니다. 첫 실행에는 인터넷 연결과 모델 다운로드가 필요하며, 모델 다운로드·전사에 시간이 걸립니다. 모델 가중치와 가상환경은 이 패키지에 포함되어 있지 않습니다.

URL에 `t=1s`가 있으면 1초부터 분석하며, 시작 시간이 없으면 처음부터 분석합니다. 접근·다운로드가 허용된 영상을 사용합니다.

## 설정

모든 실행 설정은 `config.py`에 있습니다.

| 설정 | 기본값·설명 |
|---|---|
| `VIDEO_URL` | 분석할 유튜브 영상 주소 |
| `WHISPER_MODEL_SIZE` | `medium` |
| `WHISPER_DEVICE` / `WHISPER_COMPUTE_TYPE` | `cpu` / `int8` |
| `CPU_THREADS` | `6` |
| `QWEN_MODEL_NAME` | `Qwen/Qwen3-ASR-1.7B` |
| `ALIGNER_MODEL_NAME` | `Qwen/Qwen3-ForcedAligner-0.6B` |
| `QWEN_DEVICE` / `QWEN_DTYPE` | `cpu` / `bfloat16` |
| `QWEN_CHUNK_SECONDS` | 약 60초 문맥으로 처리 |
| `WHISPER_OPTIONS` | 한국어, beam size 5 등 A/C 공통 설정 |
| `VAD_OPTIONS` | threshold 0.45, 침묵 1,500ms, 여유 구간 500ms |
| `NODE_PATH` | `None`이면 설치된 Node 자동 탐색 |

기존 Mac 실행에서 사용한 CPU 설정을 유지했습니다. MPS 설정은 별도 검증이 필요합니다. VAD는 발화 구간을 감지하며 인식 정확도 향상을 항상 보장하지 않습니다. 음성을 2초 단위로 강제 분할하지 않습니다.

## 파일별 역할

| 파일 | 역할 |
|---|---|
| `transcribe_compare.py` | 전체 과정과 단계별 실행 진입점 |
| `config.py` | URL, 모델, 언어, 장치, VAD와 저장 경로 설정 |
| `bootstrap.py` | Python 3.11 확인, 가상환경 생성, 패키지 설치 |
| `audio.py` | yt-dlp 다운로드와 FFmpeg 음성 변환 |
| `vad.py` | Silero VAD 실행과 음성 구간 저장 |
| `whisper_transcriber.py` | Whisper와 Whisper+VAD 전사·시간 측정 |
| `qwen_transcriber.py` | Qwen 전사와 ForcedAligner 시간 정렬 |
| `transcript_export.py` | Whisper+VAD의 TXT·SRT 출력 |
| `comparison.py` | 발화 단위 배치와 전사 차이 비교 |
| `report.py` | 실행 결과로 보고서·비교표 생성 |
| `report_export.py` | Markdown 표 정리와 Notion 복사용 HTML 출력 |
| `environment.py` | 실제 Python·패키지·장치 정보 기록 |
| `utils.py` | URL 시작 시간 해석, 시간 표시, JSON 입출력 |
| `requirements.txt` | 고정된 Python 패키지 버전 |
| `.gitignore` | 실행 결과·캐시·가상환경 등을 Git 추적에서 제외 |
| `README.md` | 설치·설정·실행 안내 |

`report.py`, `report_export.py`, `comparison.py`는 기본 실행에 필요한 코드입니다. 기존 실험의 최종 보고서는 `reports/`에 문서와 평가 근거로 보관했습니다. 실행 결과 폴더와 캐시는 포함하지 않았습니다.

## 실행 후 결과

`outputs/<URL 해시>/`는 실행 시 자동 생성됩니다.

| 파일 | 내용 |
|---|---|
| `transcript.txt` | Whisper+VAD 전체 전사 원문 |
| `transcript.srt` | 영상 기준 타임스탬프가 있는 자막 |
| `A.json`, `B.json`, `C.json` | 세 방식의 원문·시간·처리 시간 |
| `전체_전사_비교표.html` | 세 방식의 전사를 나란히 비교하는 표 |
| `notion_report.html` | 환경·코드·전체 원문·분석 보고서 |
| `.md`, 기타 `.json` | Markdown 원본과 상세 실행 기록 |

Notion에는 HTML 문서를 브라우저에서 열어 화면에 표시된 내용을 복사합니다. 표는 시간 열과 전사 열을 구분하며 셀 안에 줄바꿈 태그를 넣지 않습니다. 기본 보고서의 모델 간 유사도는 정답 대비 정확도가 아닙니다.

음성·모델 캐시는 `work/`, 패키지는 `.venv/`에 자동 저장됩니다. `output/`, `outputs/`, `work/`, `.venv/`, `backup/`와 로그는 `.gitignore`로 제외합니다. 해당 실행 폴더는 이 패키지에 없습니다. 선별된 최종 보고서와 전사·평가 근거는 `reports/`에 별도로 포함했습니다.

## 실험 보고서

기존 영상의 실제 전사 결과와 제공 정답을 비교한 기록입니다. 이 패키지를 정리하면서 모델 전사를 다시 실행하지 않았습니다.

| 문서 | 내용 |
|---|---|
| [간단한 실험 요약](reports/2026-10-26-asr-comparison/README.md) | 정답 대비 일치율, 처리 시간, 결론과 출처 |
| [최종 전체 보고서](reports/2026-10-26-asr-comparison/FULL_REPORT.md) | 전체 코드, 파일별 역할, 세 방식의 전체 전사와 분석 |
| [전체 전사 비교표](reports/2026-10-26-asr-comparison/COMPARISON.md) | 제공 정답과 세 전사문을 시간별로 나란히 비교 |
| [Notion 복사용 전체 보고서](reports/2026-10-26-asr-comparison/FULL_REPORT.html) | 내려받아 브라우저에서 열고 본문 복사 |
| [Notion 복사용 전체 비교표](reports/2026-10-26-asr-comparison/COMPARISON.html) | 내려받아 브라우저에서 열고 표 복사 |

`reports/2026-10-26-asr-comparison/`에는 정답·전사 원문, 평가 수치와 평가 코드도 포함했습니다. 이 문서는 해당 영상에 대한 고정 실험 기록입니다. 다른 URL을 실행하면 새 결과는 `outputs/`에 생성됩니다.

## 단계별 실행

```bash
python3 transcribe_compare.py --help
python3 transcribe_compare.py --stage prepare
python3 transcribe_compare.py --stage vad
python3 transcribe_compare.py --stage whisper
python3 transcribe_compare.py --stage qwen
python3 transcribe_compare.py --stage report
```

일반 실행에는 첫 번째 실행 방법의 명령 한 줄이면 충분합니다. 단계별 실행은 앞 단계 결과가 있을 때 사용합니다. `report` 단계는 저장된 결과로 보고서를 다시 만듭니다.
