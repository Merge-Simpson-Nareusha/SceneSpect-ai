# 화면 하단 자막 검수 TC·CPU 하네스

참고 구조: `experiment/#45-fusion-quantization`의 `tools/.../run_benchmark.py`와 측정 하네스.
확인한 참고 commit: `26fbab18abd58e23b0d29cf53b882ed4ac790700`.
현재 구현은 `feat/py-subtitle-proofread`에만 추가하며 다른 브랜치를 수정하지 않습니다.
Fusion의 영상·음향·음성 모델을 실행하거나 기존 API 응답·DB를 변경하지 않습니다.
모듈의 Python 반환값 검증과 CPU 실측을 먼저 진행하는 독립 TC입니다. HTTP API 명세는 확정하지 않았습니다.

프로젝트 루트에서 전용 가상환경을 활성화한 뒤 실행합니다.

```bash
source subtitle_proofread/.venv/bin/activate
python tools/261208-01-subtitle-proofread/run_benchmark.py --self-check
```

실제 영상 성능 측정:

```bash
python tools/261208-01-subtitle-proofread/run_benchmark.py --input "/영상/경로.mp4" --outdir "outputs/subtitle_proofread_tc/실영상" --report "outputs/subtitle_proofread_tc/실영상/CPU-RESULTS.md" --threads 4
```

처리 시간·CPU 사용 시간·최대 RSS·프레임 수·실행 버전·입력 SHA-256을 기록합니다.
CPU 사용률은 1코어=100%이며 `--threads`는 OS 수준 코어 할당 제한이 아닙니다.
모델 로딩을 포함합니다. 입력 해시 계산·이미 완료된 가중치 다운로드는 실측 시간에서 제외합니다.
처음 사용할 때 가중치 다운로드가 발생하면 시간이 달라지므로 사전 실행으로 캐시를 준비한 뒤 측정합니다.
정답이 없으면 정확도를 계산하지 않습니다. 결과는 JSON·CSV·Markdown입니다.

## 재현 가능한 합성 TC

아래 영상은 소리 없는 합성 영상입니다. 입력 자막의 오탈자와 기대 교정문을 알고 있는 기능 확인용입니다.

```bash
python tools/261208-01-subtitle-proofread/make_fixture.py --output /tmp/subtitle-small.mp4
python tools/261208-01-subtitle-proofread/run_benchmark.py --input /tmp/subtitle-small.mp4 --labels /tmp/subtitle-small.labels.json --outdir outputs/subtitle_proofread_tc/small
```

한글 폰트 기본값은 macOS AppleSDGothicNeo입니다. 다른 환경에서는 `--font 한글폰트경로`를 지정합니다.
영상·정답 파일은 Git에 추가하지 않습니다. 입력은 덮어쓰지 않으며 새 파일명을 사용합니다.

파일 크기 약 995MB의 4K 비압축 AVI 생성과 측정:

```bash
python tools/261208-01-subtitle-proofread/make_fixture.py --output /tmp/subtitle-large.avi --large
python tools/261208-01-subtitle-proofread/run_benchmark.py --input /tmp/subtitle-large.avi --labels /tmp/subtitle-large.labels.json --outdir outputs/subtitle_proofread_tc/large
```

`--large`는 8초·4K·raw AVI입니다. 실제 파일 크기 처리만 확인하며, 긴 압축 실영상·다양한 자막에 대한 검증을 대신하지 않습니다.
합성 TC의 정답 문장 일치를 전체 서비스 정확도로 해석하지 않습니다.
정답 비교는 NFC·문장부호 제외·띄어쓰기 유지 기준이며, 정답 구간과 겹치는 시간이 가장 큰 출력 구간을 사용합니다.

## 결과 파일

| 파일 | 내용 |
|---|---|
| `subtitles.json` | OCR 원문·교정 제안·변경 문자 위치·설정·실행 시간 |
| `subtitles.csv` | 시간·OCR 원문 |
| `proofreading.csv` | 원문·제안·변경 부분·검수 상태 |
| `measurement.json` | CPU 측정 원시값·입력 지문·정답 대조 |
| `CPU-RESULTS.md` | 실측 요약. `--report` 지정 시 해당 경로에 누적 |

이 폴더의 [CPU-RESULTS.md](CPU-RESULTS.md)는 실제 실행한 합성 TC의 측정 기록입니다.
