# 화면 하단 자막 OCR·오탈자 검수

영상 화면 하단의 자막을 OCR로 읽고 한국어 철자·띄어쓰기 수정 제안을 반환합니다.
기본 설정에서는 원본 영상 화면 높이의 5% 이상인 글자 영역을 사용합니다.
macOS에서는 Apple Vision을, 그 외 환경에서는 EasyOCR을 사용합니다.
음성 트랙은 읽지 않습니다. Gemini 검수에는 OCR로 읽은 자막 텍스트만 전송합니다.
원문·영상·자막 파일을 자동 수정하지 않습니다. 이 모듈은 기존 서비스와 독립된 로컬 기능입니다.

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

## 참고

- [EasyOCR API](https://www.jaided.ai/easyocr/documentation/)
- [Apple Vision 텍스트 인식](https://developer.apple.com/documentation/vision/vnrecognizetextrequest)
- [ET5 한국어 교정 모델](https://huggingface.co/j5ng/et5-typos-corrector)
- [Gemini 구조화 출력](https://ai.google.dev/gemini-api/docs/structured-output)
- [모델 사용 코드·학습 배경](https://github.com/jongmin-oh/korean-typos-corrector)
