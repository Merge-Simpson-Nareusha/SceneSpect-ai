# 화면 하단 자막 OCR·오탈자 검수

영상 화면 하단의 자막을 OCR로 읽고 한국어 철자·띄어쓰기 수정 제안을 반환합니다.
기본 설정에서는 원본 영상 화면 높이의 5% 이상인 글자 영역을 사용합니다.
macOS에서는 Apple Vision을, 그 외 환경에서는 EasyOCR을 사용합니다.
음성 트랙은 읽지 않습니다. Gemini 검수에는 OCR로 읽은 자막 텍스트만 전송합니다.
원문·영상·자막 파일을 자동 수정하지 않습니다. 터미널에서 실행하거나 Fusion 업로드 요청에서 자막 검수를 선택할 수 있습니다.

- [배포 연동 및 기능 확인용 API·DB 명세](#배포-연동-및-기능-확인용-apidb-명세)
- [배포 연동 실험 결과](#배포-연동-실험-결과)

## 구성

| 파일 | 역할 |
|---|---|
| `config.py` | OCR 영역·샘플링·교정 모델·revision·토큰·CPU 설정 |
| `ocr.py` | OCR 방식 선택, EasyOCR 인식, 텍스트 박스 순서 정리 |
| `apple_vision.py` | Apple Vision 한국어·영어 인식, 픽셀 좌표 변환 |
| `extractor.py` | 프레임 읽기·하단 영역 선택·완전히 같은 반복 자막 병합 |
| `spellcheck.py` | ET5 한국어 교정, 원문 대비 문자 위치·변경 부분 계산 |
| `gemini.py` | Gemini의 JSON 치환 제안을 검증해 원본 자막에 적용 |
| `api.py` | Python 호출 진입점. HTTP 서버가 아님 |
| `subtitle_export.py` | JSON·CSV 저장 |
| `utils.py` | 시간 표시·JSON 처리 |
| `__main__.py` | 터미널 실행 옵션과 결과 출력 |
| `test_core.py`, `test_spellcheck.py` | 병합·차이 위치·원문 보존·실패 상태·출력 검증 |

## 설치·실행

프로젝트 루트에서 Python 3.11 전용 가상환경을 사용합니다. 기존 팀 환경은 수정하지 않습니다.

```bash
cd ~/파이썬/SceneSpect
source subtitle_proofread/.venv/bin/activate
python -m pip install -r subtitle_proofread/requirements.txt
python -m subtitle_proofread --input "subtitle_proofread/videos/테스트.mp4" --end 30
```

가상환경이 없는 새 컴퓨터는 먼저 `python3.11 -m venv subtitle_proofread/.venv`를 실행합니다.
`--end 30`을 빼면 전체 영상을 처리합니다. `videos/`에 넣은 영상·모델 캐시·가상환경은 Git에서 제외합니다.
Apple Vision은 macOS에 내장되어 있습니다. `requirements.txt`에서 Python 연동 패키지를 설치합니다.
EasyOCR을 선택하면 첫 실행에 OCR 가중치를 받습니다. Apple Vision은 인식 중 자동 언어 교정을 끕니다.
터미널 검수의 기본값은 Gemini입니다. `GEMINI_API_KEY`는 터미널 환경 변수나 Git에서 제외되는 `subtitle_proofread/.env`의 `GEMINI_API_KEY=...` 설정에서 읽습니다.
필요하면 `GEMINI_MODEL`로 모델을 지정합니다. 기본값은 `gemini-3.1-flash-lite`입니다.
Gemini는 `{"changes":[{"original":"너가","replacement":"네가"}]}` 형식으로 치환만 반환합니다.
코드는 원문에 정확히 한 번 등장하는 짧은 한글 치환을 확인해 수정본을 구성합니다.
ET5를 사용하려면 `--spellcheck-backend et5`를 지정합니다. 첫 실행에 약 1.3GB를 받고 캐시를 재사용합니다.
기존 Python 호출은 ET5를 사용하며, `proofread_video(..., spellcheck_backend="gemini")`로 Gemini를 선택합니다.

| 옵션 | 기본값 | 역할 |
|---|---|---|
| `--input` | 필수, JSON과 택일 | 로컬 영상 파일 |
| `--subtitles-json` | 선택 | 저장된 OCR 결과로 교정만 다시 실행 |
| `--ocr-only` | 미사용 | 맞춤법 검사 없이 기존 OCR 기능만 실행 |
| `--spellcheck-backend` | `gemini` | Gemini 부분 치환 또는 기존 로컬 ET5 |
| `--ocr-backend` | `auto` | macOS는 `apple-vision`, 그 외는 `easyocr`. 방식을 직접 지정해 비교 가능 |
| `--output` | `outputs/subtitle_proofread/영상이름` | 결과 폴더 |
| `--interval` | `0.5` | OCR 샘플 간격, 초 |
| `--region` | `0 0.55 1 1` | 왼쪽·위·오른쪽·아래 비율, 하단 45% |
| `--min-confidence` | `0.35` | OCR 박스 최소 신뢰도 |
| `--min-text-height` | `0.05` | 원본 영상 높이 대비 글자 영역의 최소 높이. 작은 자막은 값을 낮춰 검사 |
| `--max-gap` | `1.0` | 동일 자막의 최대 병합 관측 간격, 초 |
| `--start`, `--end` | 처음·끝 | 분석할 영상 시간 범위, 초 |

OCR을 반복하지 않고 검수만 재실행:

```bash
python -m subtitle_proofread --subtitles-json "outputs/subtitle_proofread/테스트/subtitles.json"
```

## 반환·출력

Python 함수 `subtitle_proofread.api.proofread_video(input_path, output_dir=None)`는 dict를 반환합니다.
`output_dir`를 지정하면 파일로도 저장합니다. 기존 서비스의 HTTP API 응답 명세는 변경하지 않습니다.

| 파일·필드 | 내용 |
|---|---|
| `subtitles.json` | 원본 OCR 샘플·병합 구간·교정 결과·설정·모델 revision·버전·단계별 시간 |
| `ocr_backend`, `ocr_revision`, `ocr_languages` | 사용한 OCR 방식, Apple Vision 인식 revision, 인식 언어 |
| `subtitles.csv` | 기존 형식 유지: 시작 시간·종료 시간·OCR 원문 |
| `proofreading.csv` | 수정 제안이 있는 구간의 원문·제안·변경 부분·확인 상태 |
| `proofreading[].text` | OCR 원문, 덮어쓰지 않음 |
| `proofreading[].suggested_text` | 문장부호만 바꾸는 제안을 제외한 교정 제안 |
| `proofreading[].model_suggestion` | 필터 전 모델 원래 출력 |
| `proofreading[].changes` | Python 문자열 기준 문자 위치와 변경 전·후. end는 포함하지 않음 |
| `proofreading[].start/end` | 원본 영상 기준 초 단위 시간 |
| `proofreading[].review_required` | 화면 확인 필요 여부 |

터미널에는 시간별 추출 자막 전체가 나오고, 이어서 오탈자 수정 제안이 표시됩니다.
자막 목록에서 연속된 문구가 공백만 다르면 최초 OCR 문구와 합친 시간 범위를 표시합니다.
모든 추출 문구와 검수 상태는 `subtitles.json`에서 확인할 수 있습니다.
터미널과 검수 CSV에서는 인접 구간의 자막과 철자 제안이 공백만 다르면 한 건으로 표시합니다.
터미널의 수정 제안은 시간, 원본, 수정본을 한 줄씩 표시합니다. 여러 줄 자막은 ` / `로 나눠 표시합니다.
공백만 바꾸는 제안이 인접 구간의 OCR 결과와 같으면 `spacing_uncertain`으로 표시합니다.
이 경우 터미널과 검수 CSV의 수정 목록에서는 제외하고, 전체 JSON에 원문·제안·인접 구간 근거(`spacing_evidence`)를 남깁니다.

| 상태 | 의미 |
|---|---|
| `suggestion` | 철자·띄어쓰기 수정 제안 있음 |
| `spacing_uncertain` | 인접 OCR 결과의 띄어쓰기가 달라 화면 확인 필요 |
| `review_required` | 단어 전체 삭제 또는 큰 문구 변경. 전체 JSON에 남기고 터미널과 검수 CSV의 수정 목록에서는 보류 |
| `no_suggestion` | 모델의 수정 제안 없음. 맞춤법 정답 판정이 아님 |
| `not_checked` | 입력 제한·지원하지 않는 문자·한국어 없음 등으로 검수 안 됨 |

교정 모델 로딩·실행이 실패하면 OCR 결과와 `spellcheck.status=failed`를 저장한 뒤 오류를 반환합니다.
Gemini HTTP 503 등 일시 오류는 최대 두 번 재시도합니다. 재시도 후에도 실패한 구간은 검수 미완료로 기록합니다.
일시 오류가 연속으로 두 구간에서 계속되거나 요청 한도에 도달하면 추가 호출을 멈추고 그때까지의 결과를 저장합니다.
입력 제한을 넘는 문장을 조용히 자르거나 검수 실패를 정상 판정으로 바꾸지 않습니다.
줄바꿈은 보존하고 각 줄을 검수합니다. 철자와 띄어쓰기가 다른 OCR은 별도 구간으로 남깁니다.
모델이 임의로 덧붙이는 마침표·물음표 등 문장부호만의 변경은 검수 제안에서 제외합니다.
같은 결과 폴더를 다시 지정하면 이전 결과 파일을 덮어씁니다.

## 검증·한계

```bash
python -m unittest subtitle_proofread.test_core subtitle_proofread.test_spellcheck subtitle_proofread.test_gemini -v
python tools/261208-01-subtitle-proofread/run_benchmark.py --self-check
```

CPU 측정 하네스와 합성 영상 생성기는 `tools/261208-01-subtitle-proofread/`에 있습니다.
시간은 프레임 번호/FPS와 샘플 간격을 이용한 추정값입니다. 가변 FPS·짧은 자막·장면 전환의 경계를 별도 확인해야 합니다.
선택 영역 안의 큰 로고·간판이나 자막과 하나의 영역으로 감지된 채팅도 읽힐 수 있습니다.
OCR 오인식과 실제 화면 자막의 오탈자는 자동으로 구분하지 않습니다.
ET5는 학습된 한국어 구어체 교정 모델이며 모든 오탈자를 검출하거나 고유명사·신조어를 보존한다고 보장하지 않습니다.
수정 제안은 화면을 대조해 검토합니다. 합성 영상 결과를 실영상 전체 정확도로 해석하지 않습니다.

## 배포 연동 및 기능 확인용 API·DB 명세

### 작업 범위

`deploy`의 `c7ca698`에서 분기한 `feat/py-subtitle-proofread`에서 작업했다. 사용자가 영상 업로드 시 자막 검수를 요청하면 Fusion 워커가 기존 분석을 수행한 뒤, 같은 영상의 화면 하단을 OCR로 읽고 Gemini로 철자를 검수한다. 이 문서는 팀 내부의 기능 확인용이다. 서비스용 API 계약은 후속 협의에서 확정한다.

### 처리 흐름

`영상 업로드 → SQLite 작업 등록 → Fusion 분석 → 하단 자막 OCR → Gemini 철자 검수 → 같은 분석 결과로 조회`

| 위치 | 변경 내용 |
|---|---|
| `fusion/api.py` | 업로드 폼에 선택 필드 `subtitle_proofread` 추가. 작업 응답에 `subtitle_status` 제공 |
| `fusion/jobs.py` | `analyses.subtitle_status`를 초기화·마이그레이션하고 작업 종료 시 갱신 |
| `fusion/worker.py` | 요청한 작업에서만 자막 검수를 별도 프로세스로 실행. 자막 결과를 기존 결과 JSON에 저장한 뒤 작업 상태를 갱신 |
| `Dockerfile`, `requirements-fusion-api.txt` | 자막 모듈과 EasyOCR을 기존 이미지에 포함 |
| `compose.yaml`, `.env.example` | 워커에만 Gemini 설정과 OCR 모델 캐시 경로 전달 |
| `tests/test_subtitle_deployment.py` | 임시 SQLite, FastAPI 테스트 클라이언트, 워커 경로를 사용해 연동 검증 |

### DB와 결과 저장

API와 워커가 공유하는 SQLite의 `analyses`에 `subtitle_status TEXT NOT NULL DEFAULT 'not_requested'`를 추가한다. 시작 시 기존 DB의 컬럼 유무를 확인한 뒤 필요한 경우 한 번만 추가한다. 기존 작업의 상태와 결과 경로를 보존한다. OCR 원문과 수정 제안은 같은 작업의 `result.json`에 저장하고, 기존 작업 보존 기간을 따른다.

| 자막 상태 | 의미 |
|---|---|
| `not_requested` | 자막 검수를 요청하지 않은 작업 또는 기존 작업 |
| `pending` | 작업 대기 중이거나 워커에서 분석 진행 중 |
| `succeeded` | 자막 검수 완료. 읽은 자막 또는 수정 제안이 0건인 경우도 포함 |
| `partial` | 일부 자막만 검수 완료 |
| `failed` | 검수 실패, 시간 초과, 또는 선행 Fusion 분석 실패. OCR 결과를 이미 저장했다면 자막 원문을 제공 |

자막 단계는 기존 작업 시간 한도의 남은 시간만 사용한다. 자막 검수에서 오류가 나도 완료된 Fusion 결과는 조회할 수 있다. 선행 Fusion 분석 자체가 실패하면 기존과 같이 작업 전체를 실패로 처리한다.

### 기능 확인용 API

기존 배포 환경의 모델·장치 설정을 사용한다. 배포의 `.env`에 `GEMINI_API_KEY`를 설정한 뒤 기존 Compose 절차로 이미지를 다시 빌드한다. `GEMINI_MODEL` 기본값은 `gemini-3.1-flash-lite`다. Linux 워커는 EasyOCR을 사용하고 OCR 가중치는 공유 모델 캐시의 `/cache/subtitle-ocr`에 저장한다. Gemini에는 OCR로 읽은 텍스트를 전송한다.

```bash
curl -fsS "http://127.0.0.1:8080/v1/analyses" \
  -H "Authorization: Bearer ${FUSION_API_KEY}" \
  -F "video=@/path/to/video.mp4" \
  -F "subtitle_proofread=true"
```

업로드 응답의 `analysis_id`를 넣어 상태를 조회한다.

```bash
curl -fsS "http://127.0.0.1:8080/v1/analyses/${ANALYSIS_ID}" \
  -H "Authorization: Bearer ${FUSION_API_KEY}"
```

작업의 `status`가 `succeeded`가 되면 결과를 조회한다.

```bash
curl -fsS "http://127.0.0.1:8080/v1/analyses/${ANALYSIS_ID}/result" \
  -H "Authorization: Bearer ${FUSION_API_KEY}"
```

자막을 요청한 작업 결과의 `subtitle_proofread`에 상태, OCR 구간(`segments`), 검증된 수정 제안(`suggestions`), 검수 요약과 처리 시간을 담는다. 구간의 `start`·`end`는 영상 시작 기준 초다. `subtitle_proofread` 폼을 생략한 작업은 기존 분석 경로를 사용한다.

결과 조회 API의 자막 수정 제안에는 영상 시작 기준의 `start_ms`·`end_ms`를 함께 제공한다. 영상 플레이어는 `start_ms / 1000`으로 이동할 수 있다. 자막 후보는 `subtitle_proofread.suggestions`에서 조회하며 종류는 `subtitle_typo_candidate`다.

```json
{
  "event_type": "subtitle_typo_candidate",
  "start": 1.125,
  "end": 2.75,
  "start_ms": 1125,
  "end_ms": 2750,
  "text": "날씨가 조아요",
  "suggested_text": "날씨가 좋아요"
}
```

실측 및 재검증 방법은 [연동 실험 결과](#배포-연동-실험-결과)에 정리했다.

## 배포 연동 실험 결과

### 실험 조건

2026-12-09에 Apple Silicon macOS와 Python 3.11.17 환경에서 EasyOCR CPU와 Gemini를 사용했다. FastAPI 테스트 클라이언트로 영상을 실제 업로드했고, 임시 SQLite에 저장한 작업을 워커에서 실행했다. 선행 Fusion 모델 호출만 테스트 대역으로 대체했다. 자막 단계는 실제 OCR 모델 가중치와 Gemini 요청으로 실행했고 작업 상태와 결과는 기존 HTTP 경로에서 읽었다.

두 입력은 저장소의 [합성 영상 생성기](../tools/261208-01-subtitle-proofread/make_fixture.py)로 만든 무음 영상이다. 파이프라인을 각각 한 번 실행했으며 OCR 모델은 기존 캐시를 사용했다. 운영 DB는 사용하지 않았다.

### 처리 시간과 CPU

| 입력 | 파일 크기 | 워커 처리 | OCR | Gemini 검수 | 자막 자식 프로세스 CPU 시간 | 평균 CPU 사용률 | 최대 RSS |
|---|---:|---:|---:|---:|---:|---:|---:|
| 4초 MP4 | 69,127 B | 43.677초 | 6.542초 | 36.783초 | 7.817초 | 17.9% | 1,852.2 MiB |
| 8초 4K 비압축 AVI | 995,404,950 B | 14.373초 | 10.807초 | 3.073초 | 19.729초 | 137.3% | 2,855.9 MiB |

워커 처리 시간은 업로드 완료 이후 측정했다. CPU 사용률은 자식 CPU 시간 ÷ 워커 경과 시간으로 계산했고 CPU 코어 하나를 100%로 본다. RSS는 측정 순서에서 종료된 자식 프로세스의 누적 최대값이다. Gemini 시간에는 네트워크 대기가 포함된다.

### OCR 및 검수 결과

| 입력 | OCR 원문 일치 | 수정 제안 일치 | 검수 미완료 | 상태 조회 |
|---|---:|---:|---:|---|
| 4초 MP4 | 2/2 | 2/2 | 0건 | `succeeded` |
| 8초 4K AVI | 2/2 | 2/2 | 0건 | `succeeded` |

| 두 영상에 넣은 정답 원문 | 실제 OCR | 기대 수정본 | 실제 수정본 |
|---|---|---|---|
| 오늘은 날씨가 조아요 | 오늘은 날씨가 조아요 | 오늘은 날씨가 좋아요 | 오늘은 날씨가 좋아요 |
| 내일 학교에 갈께요 | 내일 학교에 갈께요 | 내일 학교에 갈게요 | 내일 학교에 갈게요 |

분모는 두 영상에 반복 사용한 합성 자막 각각 2개다. 장시간 실영상 정확도와 GPU 배포 성능은 미측정 상태다.

### 연동 검증

| 확인 항목 | 결과 |
|---|---|
| 배포 연동 자동 테스트 | 7개 통과. 기존 DB 마이그레이션, 요청 여부, 성공·부분 완료·검수 실패·시간 초과, 선행 Fusion 실패 |
| 기존 자막 모듈 단위 테스트 | 28개 통과 |
| Docker Compose 설정 | 기본 및 GPU 오버레이 구성 검사 |
| Linux 컨테이너 배포 실행 | 로컬 Docker 엔진 연결 불가로 이미지 빌드와 컨테이너 실행 미검증 |

프로젝트 루트에서 자막 모듈과 Fusion API 테스트 의존성(`fastapi`, `python-multipart`, `httpx`)을 설치한 Python으로 실행한다.

```bash
python -m unittest discover -s tests -p 'test_subtitle_deployment.py' -v
python -m unittest subtitle_proofread.test_core subtitle_proofread.test_spellcheck subtitle_proofread.test_gemini
docker compose -f compose.yaml -f compose.gpu.yaml config --quiet
```

배포 이미지에서 재검증할 때는 [기능 확인용 API 절차](#기능-확인용-api)를 따른다.

## 참고

- [EasyOCR API](https://www.jaided.ai/easyocr/documentation/)
- [Apple Vision 텍스트 인식](https://developer.apple.com/documentation/vision/vnrecognizetextrequest)
- [ET5 한국어 교정 모델](https://huggingface.co/j5ng/et5-typos-corrector)
- [Gemini 구조화 출력](https://ai.google.dev/gemini-api/docs/structured-output)
- [모델 사용 코드·학습 배경](https://github.com/jongmin-oh/korean-typos-corrector)
