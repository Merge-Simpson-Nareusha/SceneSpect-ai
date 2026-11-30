# Fusion FP32·Static QDQ E2E 결과

## 먼저 볼 내용

같은 70분 합본을 각 구현으로 두 번 처리했다. 측정 wall time 중앙값은 FP32 37분 33초, Static QDQ 28분 47초였고, QDQ의 프로세스 peak RSS 중앙값은 약 2.59 GiB로 FP32의 2.95 GiB보다 12.1% 낮았다. 관측 실행은 각각 2회뿐이고 시간이 크게 흔들렸으므로, 이 숫자는 현재 M5 CPU에서 얻은 탐색 결과다.

샷의 label proxy 기준 accuracy는 두 버전 모두 87.5%였지만, unique 샷은 16개(비폭력 14, 폭력 2)뿐이다. 개별 샷을 사람이 판정한 정답이 아니어서 양자화의 정확도 무하락을 입증하지 않는다. 기존 AIRTLab+VID 라벨 평가에서는 Static QDQ accuracy가 FP32보다 0.14%p 낮았다. 정확도 저하가 절대로 허용되지 않는다면 FP32를 선택하는 것이 맞다.

사용자가 추가 실험을 중단하도록 지시해 세 번째 측정은 실행하지 않았다. 두 번의 관측값 각각, 중앙값 및 범위를 함께 적는다. 표본이 2개이므로 p95는 제시하지 않는다.

## 두 판의 실행 구조

두 소스 스냅샷은 다음 Fusion 흐름에서 영상 추론기만 다르다.

1. 장면 경계와 CLIP 프레임 처리
2. R(2+1)D 영상 점수: FP32는 Torch checkpoint, Static QDQ는 ONNX Runtime CPU INT8 per-channel
3. 동일한 샷별 Whisper medium + Silero VAD 및 YAMNet 오디오 이벤트 분석
4. 동일 score threshold 0.5, 오디오 threshold 0.3, Fusion 이벤트 결합 및 JSON 출력

같은 가중치 계보, 16-frame 샘플링/전처리, 입력, 게이트와 결과 계약을 유지했다. 배포 코드의 thread 동작은 같지 않다. Torch 경로는 `OMP_NUM_THREADS=4`로 실행됐고 ONNX Runtime은 intra-op 기본 auto thread 수를 썼다. Whisper는 config의 CPU 6 thread다.

## 입력과 재현 조건

| 항목 | 값 |
|---|---|
| 합본 | 70분, 1,014,935,711 bytes (약 968 MiB) |
| 타임라인 | 비폭력 서울 산책 0–2,100초, 격투 경기 2,100–4,200초 |
| 코덱 | H.264 1280×720 30fps, AAC 48kHz stereo |
| SHA-256 | `a191a645bc398409ab6e955b42644cd7992cf470c7b39af0e92ac0baf4963de1` |
| threshold | 0.5; 결과에 따라 조정하지 않음 |
| 측정 순서 | FP32 1회 → QDQ 1회 → QDQ 2회 → FP32 2회; 동시 모델 실행 없음 |
| warm-up | 버전별 1회, 측정 통계에서 제외 |
| 모델/코드 | FP32 `deploy` @ `c7ca6981`; QDQ `feature/#45-quantized-fusion-deploy` @ `7cebb978` |

원본 동영상 권한 근거와 SHA는 [`data/261130-03-fusion-e2e-benchmark/manifest.csv`](../../data/261130-03-fusion-e2e-benchmark/manifest.csv), 구간 변환 조건과 합본 해시는 [`261130-03-composite-manifest.csv`](../../data/261130-03-fusion-e2e-benchmark/261130-03-composite-manifest.csv)에 있다. 원본 라벨은 영상 source 단위 proxy다. 개별 시간 구간 ground truth를 만들지는 않았다.

## 분류·출력 보존 지표

아래 지표는 반복 두 번에서 얻은 같은 16개 shot score를 버전별 평균한 뒤, 합본의 두 원본 구간 label proxy와 비교했다.

| 지표 | FP32 | Static QDQ | 뜻 |
|---|---:|---:|---|
| Accuracy | 87.50% | 87.50% | 전체 16개 proxy shot 중 맞은 비율 |
| Balanced accuracy | 71.43% | 71.43% | 비폭력·폭력 각각의 재현율을 평균 |
| 폭력 precision | 50.00% | 50.00% | 폭력 판정 중 proxy label이 폭력인 비율 |
| 폭력 recall | 50.00% | 50.00% | proxy 폭력 2개 중 찾아낸 비율 |
| 폭력 F1 | 50.00% | 50.00% | precision·recall 조화 평균 |
| AUROC | 0.6071 | 0.5893 | score 순위의 두 proxy label 분리 정도 |
| 혼동 행렬 (TP/TN/FP/FN) | 1 / 13 / 1 / 1 | 1 / 13 / 1 / 1 | threshold 0.5 |

FP32 대비 score MAE는 0.00888, Pearson 상관은 0.99749, threshold 0.5 판정 flip은 0/16이었다. 이는 양 버전의 출력이 비슷했다는 뜻이지 실제 라벨 정확도가 무하락임을 증명하지 않는다. 샷 16개 중 proxy 폭력이 2개라 AUROC·recall도 불안정하다.

## E2E와 하드웨어 자원

`wall`은 프로세스 시작부터 JSON 저장까지 바깥에서 잰 시간이다. CPU time은 프로세스 전체의 user+system 시간이고, 여러 코어를 동시에 쓰므로 wall time보다 길 수 있다. RSS는 해당 프로세스의 최고 resident memory이며 GPU 메모리는 호스트에 NVIDIA GPU가 없어 측정 불가다.

| 버전 | 측정 1 | 측정 2 | 중앙값 | 관측 범위 |
|---|---:|---:|---:|---:|
| FP32 wall | 25:25.8 | 49:39.7 | 37:32.8 | 25:25.8–49:39.7 |
| Static QDQ wall | 24:48.2 | 32:45.3 | 28:46.7 | 24:48.2–32:45.3 |

두 중앙값으로만 계산하면 QDQ는 이 호스트에서 8분 46초(23.4%) 짧았다. FP32 wall time이 2회차에 크게 늘어 변동이 높으므로, 23.4%를 안정된 서비스 속도 향상으로 간주하면 안 된다.

| 자원 | FP32: run 1 / run 2 (중앙값) | QDQ: run 1 / run 2 (중앙값) |
|---|---|---|
| CPU user time | 1:25:13.7 / 1:48:54.2 (1:37:03.9) | 1:25:37.3 / 1:41:22.7 (1:33:30.0) |
| CPU system time | 4:37.7 / 9:47.8 (7:12.8) | 4:58.6 / 7:17.6 (6:08.1) |
| 평균 CPU 사용률 | 353% / 239% (296%) | 365% / 332% (349%) |
| Peak RSS | 3,054.7 / 2,988.5 MiB (3,021.6 MiB) | 2,701.0 / 2,610.4 MiB (2,655.7 MiB) |
| GPU / VRAM | 사용할 GPU 없음 | 사용할 GPU 없음 |

QDQ RSS 중앙값은 FP32보다 12.1% 낮았다. CPU thread 정책은 ONNX Runtime에서 자동이므로 실제 배포 CPU의 thread·동시성 설정에 따라 결과는 달라질 수 있다.

## Fusion stage 시간

| Stage | FP32 중앙값 (범위) | Static QDQ 중앙값 (범위) |
|---|---:|---:|
| 장면 분할·CLIP | 11:40.1 (7:52.3–15:27.9) | 7:04.9 (6:46.9–7:23.0) |
| 오디오 추출 | 5.8초 (5.2–6.4) | 3.9초 (3.5–4.4) |
| R(2+1)D video score | 25:19.9 (17:02.2–33:37.7) | 20:56.9 (17:27.5–24:26.2) |
| Whisper + VAD | 5:43.6 (3:47.3–7:39.9) | 5:35.2 (4:54.3–6:16.2) |
| YAMNet audio events | 20.2초 (20.0–20.5) | 35.5초 (25.1–45.9) |

영상 점수와 음성 전사는 서로 겹쳐 실행되므로 stage 행을 합산해 E2E wall로 읽으면 안 된다. 장면 분할도 두 코드에서 같은 구현이지만 측정시간 편차가 커서, 그 차이를 양자화 효과로 돌리지 않는다.

## 파일 크기와 변경점

| 실행 artifact | 크기 |
|---|---:|
| 기존 FP32 PyTorch `.pt` checkpoint | 376,061,593 bytes (약 358.6 MiB) |
| Static QDQ per-channel INT8 `.onnx` | 31,573,186 bytes (30.11 MiB) |
| 차이 | QDQ 파일이 약 91.6% 작음 |

이 비교는 실제 배포 코드가 읽는 FP32 checkpoint와 QDQ ONNX 파일 간 크기다. 과거의 119.37 MiB FP32 ONNX 대 30.11 MiB QDQ 비교(74.8% 감소)와 artifact 종류가 다르므로 섞지 않는다.

양자화 시 R(2+1)D 추론만 Torch FP32에서 ONNX Runtime CPU static QDQ INT8 per-channel로 바뀌었다. CLIP, Whisper, YAMNet, 샘플링, 전처리, 점수 해석, threshold 및 결과 JSON 계약은 유지했다. QDQ 모델이 없거나 hash가 맞지 않을 때 FP32 자동 fallback은 하지 않는다.

## 추천과 한계

- 정확도 하락을 허용하지 않는 요구: **FP32를 유지한다.** 이 E2E proxy에서는 두 버전이 같은 accuracy/recall을 보였지만, unique proxy shot은 16개라 엄격한 무하락을 확인할 근거가 아니다. 실제 label 평가 AIRTLab+VID n=697에서는 QDQ accuracy가 74.75%에서 74.61%(−0.14%p), 폭력 recall이 70.44%에서 69.98%(−0.46%p)로 낮았다.
- 효율과 artifact 크기를 우선하는 후보: Static QDQ. 이번 반복의 중앙값 E2E와 RSS가 낮았고 artifact가 작았지만, 2회 실행의 큰 편차와 thread 기본값 차이를 고려해 운영 배포 성능 보증으로 확대하면 안 된다.

호스트는 macOS ARM64, Apple M5 CPU, RAM 16 GB이며 Python 3.12, PyTorch 2.14, ONNX Runtime 1.32를 사용했다. GPU/VRAM은 N/A다. 결과는 Linux CUDA 배포 장비를 대표하지 않는다. 전체 비교 설계는 [`261130-03-fusion-e2e-benchmark-execution-plan.md`](../plans/261130-03-fusion-e2e-benchmark-execution-plan.md), 두 대시보드 페이지는 [`FP32`](261130-03-quantized-fusion-dashboard/261130-03-01-fp32.html)와 [`Static QDQ`](261130-03-quantized-fusion-dashboard/261130-03-02-static-qdq.html)다.
