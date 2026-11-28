# 환경·원인 미확인 실험 재확인 결과

- 완료일: 2026-11-29
- 배치 상태: 완료 — FP32 timing 9/9, RWF official validation 400/400, CLIP reference diagnostic 2개 환경
- 계획: [재측정 계획](../../plans/261129-01-experiment-provenance-recheck-plan.md), [CLIP 차이 진단 계획](../../plans/261129-02-clip-reference-mismatch-diagnostic-plan.md)
- 실행 로그: `rerun-batch.log`, `clip-reference-w4-detail-diagnostic.log`

## 판정 요약

| 과거 미확인 항목 | 확인 결과 | 상태 |
|---|---|---|
| A0 과거 기준선 환경 | 원본 `summary.json`에 당시 Git/image/library/thread/load가 없음. 값은 사후 복원할 수 없음. 새 A0c 3회는 지문 완비 | 과거 행은 `not_recorded_in_source`; 새 기준선은 기록 완료 |
| scene_split 과거 기준보다 긴 잔차 | 현재 전체 pipeline scene_split median 162.624s, 독립 scene_split median 151.993s. 환경 미기록 기준 112.75s와의 차이는 재현되지만 인과 비교는 아님 | 현재 수치·변동 기록 완료; 과거 차이 원인은 미확정 |
| YAMNet pipeline/단독 차이 | 전체 pipeline stage median 14.544s, 단독 stage median 11.078s (차이 3.466s). 과거 23.1s 대 10.9s 차이는 재현되지 않음 | 현 차이는 확인; 기존 격차의 원인은 미확정 |
| RWF-2000 official val 요약 지문 | 400개 모두 성공, 200/class. 기존 세 ONNX 모델 SHA·정렬된 400개 입력·혼동행렬/주요 지표와 일치 | 재현 완료, 전체 환경 기록 |
| CLIP 12 cuts 대 14 cuts | W4의 동일 Torch 2.7.1 / OpenCV 4.10.0 / Transformers 4.57.1, 같은 input SHA와 model weight SHA에서 `1cf4367^`와 현재 코드 모두 14 cuts. B2.0 세 반복도 14 cuts | detector streaming 최적화는 원인이 아님. 2026-11-18 원본 실행 지문이 없어 정확한 당시 원인은 복원 불가 |
| video decoder seek 가설 | A7의 seek/sequential 비교로 이미 측정됨 (점수 parity exact); 이번 요청에서 재실행 불필요 | 이전 확인 유지 |

## timing 재측정

기존 `harness/run_pipeline.py`와 `measure.lock`을 사용했다. 세 반복은 A0c → A1c scene_split → A1c audio_events 순서로 직렬 실행했다. 모든 timing JSON에 Git, image digest, runtime/library, thread env, host load 시작값을 남겼다. 세 run의 시작 load는 6 미만이었지만 일부 실행 도중 6을 넘은 표본이 있어 각 raw `load.log`를 함께 본다.

| 지표 | run 값 (초) | 중앙값 | 범위 |
|---|---:|---:|---:|
| A0c 전체 Fusion FP32 | 408.82 / 414.38 / 422.36 | 414.38 | 408.82–422.36 |
| A1cS scene_split 단독 wall | 157.83 / 160.39 / 180.12 | 160.39 | 157.83–180.12 |
| A1cS scene_split stage | 149.812 / 151.993 / 171.435 | 151.993 | 149.812–171.435 |
| A1cY audio_events 단독 wall | 24.16 / 23.98 / 23.27 | 23.98 | 23.27–24.16 |
| A1cY audio_events stage | 11.078 / 11.239 / 10.381 | 11.078 | 10.381–11.239 |
| A0c pipeline audio_events stage | 14.958 / 14.544 / 13.773 | 14.544 | 13.773–14.958 |

A0c 실행은 image `sha256:33b7a7fdaf4ce4710d84eb82578f78655049772d4c087d12cf1e65ff3fe21a05`, CPU 4, offline HF, thread env 4 intra / 1 inter 조건이다. Docker daemon은 ARM64 호스트였고 image는 `linux/amd64`로 실행됐다. 이 시간은 emulation host에서 얻은 진단값이며 Linux x86 실서버 속도 결론이 아니다.

새 A0c median 414.38s와 이전 historical 351.258s를 빼서 성능 악화율을 결론 내리지 않는다. 이전 값에는 환경 지문이 없다. scene_split과 YAMNet의 현재 pipeline 대 단독 차이는 관찰됐지만, 코드 경로·동시 모델 상태·시점 부하가 원인이라는 추가 분해 증거는 없다.

## RWF-2000 고정 threshold 평가

평가기: 기존 `evaluate_r2plus1d.py`, native macOS ARM64, Python 3.12.0 / Torch 2.14.0 / ONNX Runtime 1.32.0 / OpenCV 4.14.0, intra 2 / inter 1, threshold 0.5. 학습·보정·threshold tuning은 하지 않았다. JSON에 OS·machine·processor·CPU count·load·시각·Git, manifest SHA, 4개 모델 SHA가 있다.

| 모델 | Accuracy | Macro F1 | FP32 ONNX 대비 0.5 flip | 평균 모델 추론 (초/clip) | 파일 |
|---|---:|---:|---:|---:|---:|
| Torch FP32 | 85.75% | 0.8555 | 0 | 0.261 | 358.5 MiB |
| ONNX FP32 | 85.75% | 0.8555 | 기준 | 0.701 | 119.4 MiB |
| ONNX dynamic INT8 | 85.50% | 0.8532 | 5/400 (1.25%) | 0.313 | 30.0 MiB |
| ONNX static QDQ per-channel | 85.75% | 0.8555 | 0/400 | 0.207 | 30.1 MiB |

이 추론 초/clip은 한 번의 ARM64 평가에서 모델 forward 부분만 잰 값이며 반복 성능 gate가 아니다. 과거 저장 결과와 세 ONNX의 SHA가 동일하고 400 input 순서 및 주요 지표가 정확히 일치했다. 전체 항목별 점수와 manifest는 [RWF 재실험 JSON](rwf2000-official-val-rerun.json)에 있다.

## CLIP reference 비교와 경계

원본 2026-11-18 결과는 12 cut times를 포함하지만 실행 시 Git SHA·Transformers/PyTorch/OpenCV 버전·CLIP weight SHA를 보존하지 않았다. 같은 W4 runtime에서 `1cf4367^` 이전 detector와 현재 detector를 재생했을 때 둘 다 14 cuts였고 timestamps도 서로 같았다. 따라서 11월 19일 streaming/batch detector 변경은 12→14 차이를 만들지 않았다. 입력 SHA는 `21485a54515f21e03d38904a07b0c674f1a181568a28d29b9f01577a09f9c8c3`, 현재 재생 CLIP snapshot revision은 `3d74acf9a28c67741b2f4f2ea7635f0aaf6f0268`, weight SHA는 `a63082132ba4f97a80bea76823f544493bffa8082296d62d71581a4feff1576f`다.

결과 JSON: [W4 동일환경 old/current 비교](clip-reference-w4-detail-diagnostic.json), [별도 최신 ARM64 runtime 비교](clip-reference-diagnostic.json). 기준 시점 지문이 없어 역사적 차이는 더 이상 정확히 역산할 수 없다. 새 대시보드는 이 항목을 **reference 실행 기록 누락으로 원인 복원 불가**라고 표시한다.

## 실패한 시도와 회복

- RWF 첫 시도는 Docker의 `fusion-api:local` (ORT 1.23.2)이 dynamic INT8 `ConvInteger` CPU kernel을 제공하지 않아 scoring 전 세션 생성 단계에서 종료됐다. 기록은 `rerun-batch.log`에 남겼다. 기존 기록과 같은 ORT 1.32.0을 무시되는 `.venv`에 설치하고 native ARM64에서 재실행해 400/400 성공했다.
- 첫 CLIP W4 런처는 Python executable symlink를 realpath로 바꾸며 W4 site-packages를 벗어나 실패했다. symlink 경로를 보존해 재실행했고 두 비교가 완료됐다. 이 실패는 inference 결과를 만들지 않았다.
- 최초 shell background 런처는 exec 종료와 함께 사라졌고 실행 파일을 만들지 못했다. 장기 실행 session으로 다시 시작해 timing 배치 전체를 완료했다.
