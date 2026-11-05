# SenceSpectSound: 음성 전사 및 폭력성 분류

로컬 영상·음성을 Whisper medium + Silero VAD로 전사한 뒤 Gemini API로 대사의 공격적 표현을 분류하는 터미널용 Python 코드입니다. 일반·욕설/모욕·폭력 위협·폭력 조장을 구분하고 시간, 원문, 이유, 수동 확인 필요 여부를 출력합니다. 영상 속 신체적 폭력을 판정하는 기능은 없습니다.

## 설치

macOS Apple Silicon, Python 3.11 기준입니다. 이 README가 있는 폴더에서 실행합니다.

```bash
brew install python@3.11 ffmpeg
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

`.env`의 `GEMINI_API_KEY`에 본인 키를 입력합니다.

```ini
LLM_PROVIDER=gemini
GEMINI_API_KEY=발급받은키
GEMINI_MODEL=gemini-2.5-flash
```

API 키를 소스에 넣거나 GitHub에 올리지 마세요. `.env`는 Git 추적에서 제외됩니다. 환경변수가 있으면 `.env`보다 우선합니다. 분류할 전사문이 선택한 API 제공업체에 전송되며 계정의 사용량·요금 정책이 적용됩니다.

## 전사와 분류 실행

`local_video/videos/`에 파일을 넣고 실행합니다. 하위 폴더도 처리합니다.

```bash
python run.py --input local_video/videos
```

특정 파일을 지정할 수도 있습니다.

```bash
python run.py --input "/로컬/영상.mp4"
```

옵션 없이 `python run.py`를 실행하면 `videos/`를 입력 폴더로 사용합니다. 최초 Whisper 실행에는 모델 다운로드가 필요합니다.

## 이미 전사한 파일만 분류

```bash
python run.py --transcript "/로컬/전사문.json"
```

Whisper JSON은 `segments: [{start, end, text}]` 형식입니다. TXT도 사용할 수 있으며 한 줄을 한 분석 단위로 처리합니다. TXT에는 시간을 추정해서 넣지 않습니다.

## 결과

영상 처리 결과는 `outputs/<입력 상대 경로와 확장자>_results/`에 저장됩니다. 같은 이름의 기존 파일이 있으면 접미사를 추가하여 보존합니다.

| 파일 | 내용 |
|---|---|
| transcript.txt / transcript.srt | 전사 원문과 자막 |
| transcript.json | 전사 원문·구간별 시작/종료 시간 |
| violence.json / violence.csv | 시간·원문·분류·이유·확인 필요 여부 |

기존 전사만 분류하면 그 전사 파일 옆에 `<이름>_violence.json`과 CSV를 저장합니다. 모든 결과는 터미널에도 출력합니다.

| 분류 필드 | 의미 |
|---|---|
| label | 0 일반 / 1 공격적 표현 있음 |
| type | normal / insult / threat / incitement |
| severity | 0 일반 / 1 욕설·모욕 / 2 폭력 위협 / 3 폭력 조장 |
| reason | 입력 대사에 근거한 분류 이유 |
| review_required | 문맥 부족·전사 오류 의심 등 수동 검토 필요 |

원문을 교정하지 않고, Whisper 구간을 문맥·종결부호·휴지에 따라 묶습니다. 앞뒤 문장은 문맥에만 사용하고 현재 발화를 분류합니다. JSON의 `completed: true`는 전체 분류 완료를 뜻합니다. 실패한 요청을 일반 판정으로 바꾸지 않습니다. 실패 시 성공한 행만 저장하며, 재실행은 처음부터 다시 분류합니다. 서버의 500/502/503/504 오류는 최대 3회 재시도합니다. 실패가 계속되면 저장된 `transcript.json`으로 분류만 다시 실행하세요.

욕설, 농담, 연기, 인용의 해석은 문맥에 따라 달라질 수 있으며 사람의 검토가 필요합니다. 이 저장소는 폭력성 분류 정확도를 확정한 평가 결과를 포함하지 않습니다.

## 코드 역할과 설정

| 파일 | 역할 |
|---|---|
| run.py | 로컬 파일 전사 → LLM 분류 실행 |
| whisper_integration.py | 독립적으로 호출 가능한 Whisper + VAD 전사 함수 |
| analyze_violence.py | 전사문 읽기·발화 묶기·문맥 전달·JSON/CSV 저장 |
| violence_classifier/client.py | .env 읽기·Gemini/OpenAI 제공업체 선택 |
| violence_classifier/gemini_client.py | Gemini API 호출·상태 확인·서버 오류 재시도 |
| violence_classifier/openai_client.py | 선택 가능한 OpenAI API 연결 |
| violence_classifier/prompts.py | 분류 기준과 문맥 프롬프트 |
| violence_classifier/classifier.py | 공통 인터페이스·분류 응답 검증 |
| transcribe.py / whisper_transcriber.py | 기존 Whisper A(일반)/B(VAD) 전사 실행 |
| config.py / vad.py | 기존 A/B 모듈의 모델·VAD 설정 |
| audio.py / transcript_export.py / utils.py | 기존 음성 추출·전사 저장·유틸리티 |

기본 `run.py`는 `whisper_integration.py`의 `MODEL_SIZE`, `CPU_THREADS`, `VAD_OPTIONS`를 사용합니다. 기본값은 medium, CPU int8, 6 threads, 한국어 고정이며 VAD threshold 0.45, 최소 침묵 1,500ms, 패딩 500ms입니다. Whisper 설정과 Gemini 모델 선택은 서로 독립적입니다.

전사만 하려면 `python transcribe.py --methods B` 또는 `transcribe_file()` 함수를 사용할 수 있습니다. 자세한 함수 계약은 `INTEGRATION.md`를 참고하세요.

OpenAI를 선택하려면 `.env`에서 `LLM_PROVIDER=openai`, `OPENAI_API_KEY`, `OPENAI_MODEL`을 지정합니다. 기본 실행에서는 Gemini 키만 필요합니다.

## 공유 범위

소스, 설명 문서, `.env.example`, 빈 입력 폴더만 공유합니다. API 키, 입력 영상·음성, 전사·분류 결과, `.venv/`, `work/`, 모델 가중치, 캐시는 제외합니다.

API 참고: [Gemini generateContent](https://ai.google.dev/api/generate-content), [OpenAI Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs?api-mode=responses).

## 전사 진행 출력 및 VAD 예외 테스트

전사 구간이 생성될 때마다 `[시작 시간 ~ 종료 시간] 전사 원문`을 즉시 출력합니다. 일반 실행은 기존처럼 VAD를 사용하며, VAD가 발화를 누락시키는 음성에 한해 `--no-vad`로 전체 음성을 전사할 수 있습니다.

```bash
python run.py --input "/로컬/음성.wav" --no-vad
```

`test_youtube.py`는 파일 상단의 `VIDEO_URL`에 지정된 단일 영상을 추출해 전사·분류합니다. 기본 테스트 영상은 VAD가 대부분의 음성을 제외한 사례이므로 **이 테스트 실행만 VAD를 끕니다**. 다른 영상에 사용할 때도 이 설정이 적용된다는 점을 확인하세요. 테스트 다운로드에는 선택 의존성 `yt-dlp`와 FFmpeg가 필요합니다. `yt-dlp`가 없다면 `python -m pip install yt-dlp`로 설치하세요.

```bash
python test_youtube.py
```

테스트 영상·음성·결과·키는 저장소에 포함하지 않습니다.
