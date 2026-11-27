# 양자화 후보 라벨 영상 실험 기록과 판정

- 실행일: 2026-11-28
- 계획: [폭력·비폭력 영상 실험 계획](../plans/261128-02-quantization-labeled-video-experiment-plan.md)
- 기존 실험 맥락: [양자화 결합 설계·실험 연혁](261128-01-quantization-integration-and-experiment-history.md)
- 업데이트된 대시보드: [양자화 결과 대시보드](261124-11-quantization-experiments/dashboard.html)

## 실험 질문을 다시 정리

- 양자화(INT8)가 기존 FP32 결과를 얼마나 보존하는가?
- 보존 여부가 실제 폭력/비폭력 정답을 기준으로도 유지되는가?
- 시간·메모리·모델 파일 측정에서 이전 대비 나아졌는가?
- 세 후보 중 무엇을 다음 단계로 가져갈 수 있고, 어떤 정보가 아직 부족한가?

앞의 1·2번은 품질 평가, 3번은 자원 평가다. 품질 결과가 좋아도 실제 서비스 성능이 빨라진다고 볼 수 없고, 파일 크기가 작아져도 RSS/처리 시간이 줄었다고 단정할 수 없다.

기존 기록은 R(2+1)D 점수가 FP32와 비슷한지, RWF validation에서 label score가 같은지, ARM64에서 단 한 번이라도 빠른지 확인했다. 하지만 사용 중인 영상 출처와 다른 조건에서 폭력을 실제로 놓치는 비율은 확인하지 못했다. 얼굴 흐림/배우 연기 조건이 명시된 외부 자료를 더해 점수 보존과 폭력 분류 품질을 분리했다. 1 GiB는 파일 크기 목표이지 표본 수 목표가 아니다. 길이·해상도·codec이 용량을 좌우하므로 독립 행동/source 수와 클래스별 metric도 함께 본다.

## 데이터 취득과 무결성

| 데이터 | 취득 내역 | 취득/검사 결과 | 사용 목적 |
|---|---|---|---|
| [AIRTLab](https://github.com/airtlab/A-Dataset-for-Automatic-Violence-Detection-in-Videos) | 저자 공식 GitHub `master.zip`, source SHA-256 `2e111fe2be74cd8821d59507ca9156edafeebe66294089160722c16fda3c29c7` | ZIP 1,100,538,961 B, 363 archive entries / MP4 350개. archive integrity PASS. 전체 MP4 SHA-256 manifest 생성. 비폭력 120개/351,665,829 B/0.328 GiB, 폭력 230개/749,180,615 B/0.698 GiB. cam1 입력은 비폭력 60개/192,230,628 B/0.179 GiB, 폭력 115개/384,849,397 B/0.358 GiB | actor-performed external test, R(2+1)D 라벨 성능 |
| [VID](https://dataverse.harvard.edu/dataset.xhtml?persistentId=doi:10.7910/DVN/N4LNZD) | Harvard Dataverse `doi:10.7910/DVN/N4LNZD`, manifest version 2. API metadata license `CC0 1.0`; 연구 접근은 학술·연구·교육 목적으로 설명 | 선택 파일 압축본 MD5 PASS: 비폭력 `nv_b_01.rar` 713,547,207 B (`9858c0e0fef9b0e2444275f42d6694e7`), 폭력 domestic `v_d_b_01.rar` 836,969,248 B (`dd95aed650c0fe193617d33d07619dc3`). 추출 manifest 524개: 204 nonviolent/713,540,872 B, 320 violent/836,928,182 B | 클래스별 약 1 GiB 데이터 총량을 구성하고 두 번째 외부 도메인 평가 |
| Bus Violence | 공식 Zenodo ZIP 449.3 MB 다운로드 시도 | 측정 전송속도 약 0.16 MB/s; 8.2 MB에서 중단. 불완전 파일 제거. 사용하지 않음 | 속도 대비 자료량이 낮아 보류 |

영상 원본·압축본·추출 파일은 `data/261128-01-quantization-labeled-video/{raw,extracted}/`에 로컬 전용으로 둔다. `.gitignore`로 제외했다. manifest, 결과 수치와 문서는 추적한다. 얼굴 블러 처리 영상과 배우 연기 자료만 고르고, 어떤 영상 원본도 이 보고서에 첨부/재배포하지 않는다.

평가 입력 manifest [quant-eval-manifest.csv](../../data/261128-01-quantization-labeled-video/quant-eval-manifest.csv), SHA-256 `de80af9da7eeab54bf8fe794fe69a9ddadb8a805194563f97abb1e113eca48e0`는 AIRTLab cam1과 선택 VID 파일을 합친 697개다. AIRTLab manifest SHA-256은 `0e71d5b53d2a931d2d0db04de7dcfdf079b350176026ef542b4e3a5320c2ead5`, VID manifest는 `33bafd55e6c8e767ee7b6d8965cb6273cacad5c64937978037102ae63688bdbe`다. 평가 class 합은 비폭력 264개, 905,771,500 B (0.844 GiB); 폭력 433개, 1,215,991,409 B (1.132 GiB). 전체 VID manifest에서 동일 SHA-256 파일 두 쌍을 확인해 평가에서 중복 제거했다. AIRTLab 쌍 카메라에서 같은 행동이 두 번 계산되는 것을 막기 위해 cam1만 사용한다. 원본 행동/source-group 수준 전체 중복 감수는 별도 데이터 큐레이션 후속이다.

## 비교 조건

- 기준 점수 threshold: 0.5 고정. 평가 영상에서 threshold·모델·보정값을 조정하지 않음.
- R(2+1)D 점수: Fusion의 `visual.py` 프레임 sampling 및 `preprocess_video` 그대로 사용. Torch checkpoint, ONNX FP32, ONNX dynamic INT8, ONNX static QDQ per-channel을 동일 프레임 입력에 적용.
- 비교: 정확도, balanced accuracy, precision, violent recall, F1, confusion; ONNX FP32 대비 score Pearson/MAE/threshold flip.
- 추론 시간: clip별 model forward 누적값만 기록한다. 파일 decode/preprocess 및 실제 서버 전체 latency와 구별한다.
- 호스트: local ARM64, Python/라이브러리/모델 SHA-256/데이터 manifest SHA-256은 결과 JSON 참조.
- 절차는 [평가 실행기](../../tools/261128-02-quantization-labeled-video/evaluate_r2plus1d.py)와 아래 명령으로 재현한다.

```bash
runs/quantization/envs/W3/bin/python tools/261128-02-quantization-labeled-video/evaluate_r2plus1d.py \
  --manifest data/261128-01-quantization-labeled-video/quant-eval-manifest.csv \
  --dataset-root data/261128-01-quantization-labeled-video/extracted \
  --view cam1 \
  --output docs/reports/261128-02-quantization-labeled-video-experiment/accuracy/airtlab-vid-r2plus1d.json
```

## 이전과의 비교

| 평가 | 자료·표본 | FP32 결과 | 최선 INT8 결과 | 의미/제한 |
|---|---|---|---|---|
| 기존 RWF-2000 | held-out official val 400, 200/class | acc .8575, violent recall .740 | static QDQ: acc .8575, recall .740, score MAE .00505, flip 0/400 | 양자화 전후 결과는 같았지만 recall .74. 이 validation은 이미 사용했으므로 재사용 금지 |
| 기존 R(2+1)D runtime | ARM64 pilot, 1회 | Torch FP32 53.09 s / 1074.7 MiB | static QDQ 45.45 s / 746.1 MiB | 14.4% stage-time 감소, 30.6% RSS 감소 신호. n=1이라 제품 성능 판정 아님 |
| 신규 AIRTLab | Cam1 only, 60 nonviolent / 115 violent | acc .5314, balanced acc .6036, violent recall .3739, F1 .5119, AUROC .7229 | static QDQ: acc .5371, balanced acc .6120, recall .3739, F1 .5150, MAE .00790, flip 1/175 (.57%) | FP32 score 보존은 양호하나 절대 violent recall은 낮음. 배우 촬영 domain의 소표본 결과 |
| 신규 AIRTLab+VID | [결합 평가 JSON](261128-02-quantization-labeled-video-experiment/accuracy/airtlab-vid-r2plus1d.json), 264 nonviolent / 433 violent, 총 697 | acc 74.75%, balanced acc 76.13%, recall 70.44% | dynamic INT8: acc 75.61%, balanced acc 76.75%, recall 72.06%; static QDQ: acc 74.61%, balanced acc 76.09%, recall 69.98% | 서로 다른 두 촬영 도메인의 성능이 크게 달라 합계만 보면 오해 가능; 아래 출처별 표 참조 |

기존 RWF 결과는 “양자화가 FP32 모델을 바꾸었는가”와 “모델 자체가 폭력을 잘 찾는가”를 분리해 보여준다. 새로운 데이터의 R(2+1)D 절대 성능은 일반화 질문을 다루며, 공식 RWF-2000 수치와 섞어 평균내지 않는다.

## 후보별 역할과 판정 기준

| 후보 | 이 데이터로 물을 수 있는 질문 | 현재 판정 |
|---|---|---|
| R(2+1)D-18 static QDQ | violent/non-violent clip 분류 정확도와 FP32 점수 보존 | **출력 보존 최선**: 결합 입력 MAE .00907/flip .43%, ONNX FP32 119.37→30.11 MiB(74.8% 감소). task accuracy 74.61%, recall 69.98%로 FP32와 비슷. 적용은 hold |
| R(2+1)D-18 dynamic INT8 | 같은 라벨 데이터에서 static 대비 분류/출력 품질 | **label 지표 최선**: 결합 accuracy 75.61%, recall 72.06%; 다만 FP32 flip 10/697(1.43%)이 임시 1% 초과, hold |
| CLIP ViT-B/32 dynamic INT8 | scene embedding과 cut 결과 보존 여부 | 이 모델은 폭력 분류 모델이 아니다. 라벨 정확도는 내지 않고 기존 B2.1 컷/embedding 평가를 사용. 새 데이터에서는 장면 컷 정답을 만들기 전까지 hold |
| YAMNet dynamic INT8 | target audio event score 보존 여부 | 영상 폭력 라벨은 audio event의 정답이 아니다. 기존 B3.1 점수/gate 비교를 사용. 이 데이터에서 새 음향 정답 검토 전까지 hold |

기존 잠정 gate(Pearson ≥.99, MAE ≤.02, flip ≤1%)는 사용자 확정값이 아니다. label accuracy, recall, output drift, runtime 도입을 같은 단일 pass/fail 값으로 합치지 않는다.

## 실행 기록 및 최종 판정

아래 행과 산출물 링크를 실행 완료에 따라 채운다.

| Domain | 상태 | 결과/근거 | 판정 |
|---|---|---|---|
| D1 출처·다운로드·데이터 검사 | 선택 자료 archive checksum, 추출, SHA-256 manifest, byte 합계 및 정확 중복 제거 완료 | [통합 평가 manifest](../../data/261128-01-quantization-labeled-video/quant-eval-manifest.csv), 264 nonviolent/0.844 GiB, 433 violent/1.132 GiB | 외부 라벨 평가는 가능; 모든 프레임/ffprobe 및 의미상 source-group audit은 후속 |
| D2 R(2+1)D label/score 비교 | 697/697 영상, 네 후보 실행 성공 | [AIRTLab JSON](261128-02-quantization-labeled-video-experiment/accuracy/airtlab-r2plus1d.json), [AIRTLab+VID JSON](261128-02-quantization-labeled-video-experiment/accuracy/airtlab-vid-r2plus1d.json), 실패 0 | 동적 INT8이 task metric 최고지만 flip gate 초과; 채택 hold |
| D2 CLIP/YAMNet 출력 품질 | 기존 B2.1/B3.1 기록 재사용 | CLIP/YAMNet은 영상 binary label classifier가 아님 | hold |
| D3 성능/메모리 비교 | forward timer와 model size는 각 1회 탐색 기록; target Linux x86 반복 계측 미실시 | 원시 JSON 및 [기존 대시보드 성능 표](261124-11-quantization-experiments/dashboard.html) | runtime 채택 판정 hold |
| D4 결과 대시보드 | 새 정확도 결과 JSON 4개 및 요약·보고서 링크 통합 | [양자화 결과 대시보드](261124-11-quantization-experiments/dashboard.html) | 결과 현황 반영 완료 |

AIRTLab R(2+1)D 핵심 수치(고정 threshold 0.5, `cam1`, n=175):

| 모델 | Accuracy | Balanced accuracy | Violent recall | Violent F1 | AUROC | FP32 점수 MAE / Pearson / flip |
|---|---:|---:|---:|---:|---:|---|
| Torch FP32 | 53.14% | 60.36% | 37.39% | 51.19% | .7229 | Torch reference |
| ONNX FP32 | 53.14% | 60.36% | 37.39% | 51.19% | .7229 | ONNX reference |
| ONNX dynamic INT8 | 54.29% | 61.63% | 38.26% | 52.38% | .7255 | .01064 / .99885 / 2/175 (1.14%) |
| **ONNX static QDQ per-channel** | **53.71%** | **61.20%** | **37.39%** | **51.50%** | **.7229** | **.00790 / .99924 / 1/175 (0.57%)** |

Static QDQ의 label accuracy는 Torch FP32보다 0.57 percentage point 높지만, 폭력 재현율은 그대로다. 잘못 놓친 폭력 sample은 FP32와 static 모두 72/115다. Dynamic INT8은 recall이 1개 늘었지만 output flip 비율이 임시 기준보다 높다. 라벨 정확도 소표본 차이를 양자화 개선 효과라고 단정하지 않는다.

### AIRTLab+VID 전체 697개 결과

| 모델 | Accuracy | Balanced accuracy | Violent precision | Violent recall | Violent F1 | AUROC | 혼동행렬 TP/FP/TN/FN | ONNX FP32 score MAE / Pearson / threshold flip |
|---|---:|---:|---:|---:|---:|---:|---|---|
| Torch FP32 | 74.75% | 76.13% | 86.40% | 70.44% | 77.61% | .8290 | 305 / 48 / 216 / 128 | Torch reference |
| ONNX FP32 | 74.75% | 76.13% | 86.40% | 70.44% | 77.61% | .8290 | 305 / 48 / 216 / 128 | reference |
| Dynamic INT8 | **75.61%** | **76.75%** | 86.43% | **72.06%** | **78.59%** | **.8307** | 312 / 49 / 215 / 121 | .01105 / .99896 / 10/697 (1.43%) |
| Static QDQ per-channel | 74.61% | 76.09% | **86.57%** | 69.98% | 77.39% | .8258 | 303 / 47 / 217 / 130 | **.00907 / .99910 / 3/697 (.43%)** |

Dynamic은 ONNX FP32 대비 accuracy +0.86 pp, violent recall +1.62 pp지만 임시 1% flip 기준을 초과해 `hold`다. Static은 MAE 및 flip이 더 낮아 출력 보존 기준을 통과하지만 task score는 사실상 FP32와 비슷하고 폭력 미검출도 130/433이다. 1% 기준 자체는 아직 제품 승인 기준으로 확정되지 않았다.

### 출처를 분리한 결과

| 출처 | n (비폭력/폭력) | 모델 | Accuracy | Violent recall |
|---|---:|---|---:|---:|
| AIRTLab cam1 | 175 (60/115) | ONNX FP32 | 53.14% | 37.39% |
| AIRTLab cam1 | 175 (60/115) | Dynamic INT8 | 54.29% | 38.26% |
| AIRTLab cam1 | 175 (60/115) | Static QDQ | 53.71% | 37.39% |
| VID blurred | 522 (204/318) | ONNX FP32 | 81.99% | 82.39% |
| VID blurred | 522 (204/318) | Dynamic INT8 | 82.76% | 84.28% |
| VID blurred | 522 (204/318) | Static QDQ | 81.61% | 81.76% |

출처 간 정확도 격차가 큽니다(AIRTLab 약 53%, VID 약 82%). 따라서 결합 75%를 단일 “실제 성능”으로 해석하면 안 됩니다. 모델이 촬영 도메인에 따라 다르게 동작하며, 두 자료는 모두 일반 CCTV 환경의 대표 표본이 아니다.

같은 실행에서 `mean_inference_seconds_per_video`는 Torch FP32 .300s, ONNX FP32 .684s, dynamic .316s, static .200s였다. 이 값은 단일 프로세스 내 clip별 forward timer이며 반복 독립 실행·전체 decode/preprocess·실제 Linux x86이 아니다. 따라서 static의 Torch 대비 33% 짧은 forward 신호도 최종 속도 gate가 아니다. ONNX FP32와 Torch의 시간 차이가 큰 점은 측정 noise/순서 영향을 의심할 이유다.

기존 Fusion에서 바뀐 구조는 모델 구조 자체가 아니다. 동일 R(2+1)D checkpoint를 ONNX로 옮기고 static QDQ에서 지원 연산의 가중치를 per-channel INT8 표현으로 양자화했다. 현재 `fusion/`은 계속 Torch checkpoint를 부르고, 양자화 ONNX는 실험용이다.

```mermaid
flowchart LR
  I[입력 영상] --> S[Fusion visual.py sampling + preprocess_video]
  S --> T[Torch R(2+1)D-18 · 동일 checkpoint · FP32]
  T --> P[softmax violent score → subclip max]
  T -. 같은 checkpoint export .-> O[ONNX FP32 기준]
  O --> OF[ONNX Runtime FP32]
  O --> D[Dynamic INT8 · 지원 연산 동적 양자화]
  O --> Q[Static QDQ INT8 · per-channel 지원 weight]
  OF --> R[동일 0.5 threshold 평가]
  D --> R
  Q --> R
  T -. 제품 경로 유지 .-> F[Fusion은 아직 Torch 실행]
```

CLIP의 image tower와 YAMNet의 audio-score branch까지 포함한 후보별 흐름은 [대시보드 모델 구조 섹션](261124-11-quantization-experiments/dashboard.html)에 각각 Mermaid로 연결했다. 이번 실험은 Fusion 서비스 경로의 통합/배포를 바꾸지 않았다.

실패 및 제외 내역:

- Bus Violence 다운로드는 네트워크 속도가 낮아 8.2 MB에서 취소했다. 데이터 무결성 검증이나 모델 실행은 하지 않았다.
- Bus Violence URL의 `?download=1`를 zsh 따옴표 없이 호출했을 때 `?` glob 오류가 발생했다. URL을 인용해 재시도했지만 전송속도가 낮아 8.2 MB에서 취소했다.
- 그 외 데이터 접근·변환·평가 실패는 재현 가능성과 원인을 확인한 경우에만 추가한다.

## domain별 후속 작업 계획

### D1 — 데이터 수집·큐레이션

- 선택한 AIRTLab/VID archive checksum·압축 해제와 SHA-256 manifest 및 중복 파일 2쌍 제외는 완료했다.
- 전체 파일의 ffprobe·전체 디코딩 여부, audio stream 유무, semantic source-group 중복 검사는 남았다.
- 산출: 후속 D1 data-quality audit 계획; 이번 평가는 고정 checkpoint 기반이므로 train/test split은 만들지 않았다.
- 산출: 추적 가능한 manifest 및 데이터 품질 요약. 모델 성능/latency 계산은 소유하지 않는다.

### D2 — 모델 품질 평가

- 독립 입력의 R(2+1)D Torch FP32/ONNX FP32/dynamic/static 고정 threshold 결과 697개를 생성했다.
- CLIP/YAMNet은 해당 폭력 라벨이 모델 목적과 맞지 않아 label accuracy를 산출하지 않았다.
- CLIP은 frame-level reference embedding/컷 정답, YAMNet은 clip audio event 정답이 생긴 뒤 task metric을 추가한다.
- 산출: 모델별 label metrics, output drift, confidence interval과 판정. 서버 runtime gate는 소유하지 않는다.

### D3 — target 환경 자원 성능

- D2 품질 결과와 모델 hash를 고정한 뒤 목표 Linux x86 host에서 CPU ISA·runtime·load·thread를 기록한다.
- 정확도 기준을 바꾸지 않고 Torch/ONNX FP32/INT8 각 3회 순차 실행, warm-up 이후 latency·RSS를 비교한다.
- 산출: 동일 입력의 반복 수치와 변동 범위. dataset/threshold/model tuning은 하지 않는다.

### D4 — dashboard 통합·판정

- D1–D3 결과 경로·manifest hash·한계를 기존 dashboard에 반영했다.
- accuracy pass만으로 제품 적용을 승인하지 않는다. 품질 및 target runtime 근거가 모두 있을 때 단계적 Fusion adapter 계획으로 넘긴다.
- 산출: dashboard 및 다음 작업 순서. raw output을 새로 산출하지 않는다.
