# SenceSpectSound

내 컴퓨터에 있는 영상 파일의 음성을 한국어로 전사하는 터미널용 Python 프로젝트입니다. Whisper medium(A)과 Whisper medium + Silero VAD(B)를 실행하고 원문·자막·시간 정보를 저장합니다.

## 환경 설정

macOS Apple Silicon과 Python 3.11을 기준으로 구성했습니다. 필요한 프로그램을 설치합니다.

```bash
brew install python@3.11 ffmpeg
```

이 README가 있는 폴더에서 가상환경을 만들고 패키지를 설치합니다.

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## 실행

`videos/` 폴더에 영상 파일이나 영상이 든 폴더를 넣고 실행합니다. 하위 폴더까지 모두 찾습니다.

```bash
python3 transcribe.py
```

최초 실행에는 인터넷 연결과 Whisper 모델 다운로드가 필요합니다.

| 옵션 | 내용 |
|---|---|
| `--methods AB` (기본값) | A와 B를 모두 실행 |
| `--methods A` | Whisper만 실행 |
| `--methods B` | Whisper + VAD만 실행 |
| `--input 폴더` | `videos/` 대신 다른 폴더에서 영상을 찾음 |
| `--force` | 이미 결과가 있어도 다시 전사 |

- 이미 전사한 파일은 건너뛰므로 중간에 멈춰도 다시 실행하면 이어서 처리합니다.
- 같은 이름으로 내용이 다른 파일을 넣으면 자동으로 다시 전사합니다.
- 한 파일이 실패해도 나머지는 계속 처리하고 마지막에 실패 목록을 출력합니다.

지원 확장자: mp4, mov, mkv, avi, webm, m4v, flv, wmv, mpg, mpeg, ts, mts, 3gp, mp3, wav, m4a, aac, flac, ogg

## 설정

`config.py`에서 변경합니다.

| 설정 | 기본값·내용 |
|---|---|
| `WHISPER_MODEL_SIZE` | `medium` |
| `WHISPER_DEVICE` / `WHISPER_COMPUTE_TYPE` | `cpu` / `int8` |
| `CPU_THREADS` | `6` |
| `WHISPER_OPTIONS` | 한국어 고정, beam 5, temperature 0, 단어 시간 포함 |
| `VAD_OPTIONS` | threshold 0.45, 최소 발화 0ms, 침묵 1,500ms, 여유 구간 500ms |
| `VIDEO_DIR` / `OUTPUT_DIR` | `videos/` / `outputs/` |

A와 B의 디코딩 설정은 같으며 B에만 Silero VAD를 적용합니다. VAD는 인식 정확도 향상을 항상 보장하지 않습니다.

## 실행 결과

영상마다 `outputs/<videos 기준 상대 경로>/`에 저장됩니다. 예: `videos/1주차/발표.mov` → `outputs/1주차/발표/`

| 파일 | 내용 |
|---|---|
| `A.txt`, `A.srt` | Whisper 전사 원문과 자막 |
| `B.txt`, `B.srt` | Whisper + VAD 전사 원문과 자막 |
| `A.json`, `B.json` | 원문·세그먼트·단어 시간·처리 시간 |
| `vad.json` | 감지된 음성 구간과 설정 |
| `audio_metadata.json` | 원본 파일 정보와 PCM 해시 |
| `source.json` | 원본 파일 변경 확인용 기록 |

모델이 반환한 전사 원문을 교정하거나 요약하지 않습니다. 변환한 음성과 모델 캐시는 `work/`에 저장합니다.

## 코드 파일

| 파일 | 역할 |
|---|---|
| `transcribe.py` | 실행 진입점, 영상 탐색과 전체 처리 |
| `config.py` | 모델·장치·언어·VAD·경로 설정 |
| `audio.py` | FFmpeg로 영상에서 16kHz mono WAV 추출 |
| `vad.py` | Silero 음성 구간 감지 |
| `whisper_transcriber.py` | Whisper A/B 전사 |
| `transcript_export.py` | TXT·SRT 출력 |
| `utils.py` | 시간 표시·JSON 처리 |
| `requirements.txt` | 직접 의존성의 고정 버전 |

## GitHub에 넣을 파일

소스 파일, `requirements.txt`, `README.md`, `.gitignore`, `videos/.gitkeep`을 공유합니다. 넣은 영상, `outputs/`, `work/`, `.venv/`, 로그와 캐시는 제외합니다.
