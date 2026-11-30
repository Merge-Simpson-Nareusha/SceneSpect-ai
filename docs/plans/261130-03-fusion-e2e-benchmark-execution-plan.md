# Fusion FP32·static QDQ 종단간 비교 설계

- 상태: 70분 균형 합본 고정; 두 버전 warm-up 및 본 측정 각 2회 완료; 사용자 요청으로 추가 실험 중단, 결과 정리 중

## 목표

사용자가 사용 권한을 확인한 YouTube 영상으로 폭력·비폭력 분류 품질과 Fusion 전체 처리 비용을 비교한다. 대상은 동일 R(2+1)D 가중치의 FP32와 `feature/#45-quantized-fusion-deploy` 정적 QDQ INT8 배포판이다.

## 표본과 권한 기록

- 영상 파일 합계 약 1 GB, 폭력·비폭력 각 약 0.5 GB를 목표로 하고 재생 시간을 균형에 맞춘다.
- 사용자가 확인한 사용 권한을 출처별로 기록한다. manifest에는 원본 URL/YouTube ID, 업로더·제목, 권한 근거, 취득 시각, 원본 시작·끝 시각, 라벨·라벨 근거, 출력 경로·크기·SHA-256, 오디오 포함 여부를 둔다.
- 원본 영상은 `data/261130-03-fusion-e2e-benchmark/raw/`에 로컬 전용으로 저장하고 Git에 포함하지 않는다. 편집·이어붙임이 필요하면 source-to-output 구간과 재인코딩 조건을 추가로 기록한다.
- 출처·라벨 증거가 불충분한 클립은 정확도 평가에서 제외한다. 데이터셋 해시를 실행 전에 고정하고 결과를 보고 threshold를 조정하지 않는다.

현재 입력은 허가 기록된 비폭력·폭력 YouTube 원본 각 35분이며 합계 980,718,365 bytes(0.981 GB)다. 원본 코덱/해상도 차이를 맞추기 위해 H.264 720p/30fps·AAC로 재인코딩하고 70분 단일 합본으로 결합했다. 합본은 1,014,935,711 bytes, 4,200.021초이며 SHA-256은 `a191a645bc398409ab6e955b42644cd7992cf470c7b39af0e92ac0baf4963de1`이다. 구간 경계와 조건은 `data/261130-03-fusion-e2e-benchmark/261130-03-composite-manifest.csv`에 기록한다. 라벨은 원본 단위 proxy이며 사람의 숏별 ground truth가 아니므로 합본의 절대 정확도는 탐색 지표로만 표시한다.

## 고정 비교 조건

- FP32 `deploy` 기준판과 static QDQ `feature/#45-quantized-fusion-deploy` 판은 고정 commit의 소스 스냅샷에서 실행한다. 같은 R(2+1)D 학습 가중치 출처, 영상 샘플링·전처리, threshold 0.5, 오디오 보존 및 동시 처리 수를 사용한다. Torch는 intra-op 4 thread, ONNX Runtime QDQ는 기본 auto thread 수다. Whisper config는 CPU 6 thread다.
- 실행할 소스 스냅샷: FP32 `deploy` @ `c7ca6981e422a3841f3de6f64aa9ff6ba07d70f3`, static QDQ @ `7cebb978187605cf46ba0b6cd72b91b995677dcb`. 가중치·전처리·기타 Fusion 모듈은 같고 video backend만 다르다.
- 각 판을 한 번 warm-up한 뒤 세 번 측정하는 안을 세웠으나, 사용자가 추가 실험 중단을 요청해 본 측정은 각 2회로 종료했다. 순서는 FP32/QDQ, QDQ/FP32로 교차했고 동일 합본을 사용했다.
- 측정: accuracy, balanced accuracy, violence precision/recall/F1, AUROC; FP32 기준 점수 MAE/Pearson/0.5 판정 flip; E2E wall과 Fusion stage 시간; peak RSS, CPU time/평균 사용률, GPU 사용률·VRAM, 모델 파일 크기. 두 반복만 있어 p95는 산출하지 않고 중앙값과 관측 범위를 제시한다.
- 기록 환경: OS·아키텍처, CPU/GPU, RAM, Python/Torch/ONNX Runtime, CPU thread 설정, 코드 commit, 모델 및 manifest SHA-256. 장비에 없는 GPU 측정은 0으로 추정하지 않고 `not available`로 남긴다.

## 실행과 판정

1. 두 고정 commit, 모델 파일·동일 가중치의 출처/해시, 실행 가능한 Fusion 경로와 라벨 자료를 점검한다.
2. 권한 있는 영상으로 입력 manifest를 작성·검증하고 두 클래스 균형 및 총 용량을 확인한다.
3. 두 판에 동일 실행 경로·입력·전처리·threshold를 적용해 warm-up과 본 측정을 수행했다. 원본 영상과 상세 실행 산출물은 Git에서 제외하고, 요약 결과를 날짜 포함 보고서에 기록한다.
4. 양자화 모델과 FP32의 label 성능·점수 보존·처리 비용을 별도 축으로 보고한다. 결측 지표, 실패 입력, 장비 차이는 명시하고 제품 배포 승인으로 확대 해석하지 않는다.

## 현재 확인된 제약

- 이 세션의 로컬 호스트는 macOS ARM64, Apple M5, RAM 16 GB이고 NVIDIA GPU는 확인되지 않았다. 따라서 이곳의 결과는 Linux x86/CUDA 서버 성능을 대표하지 않는다.
- 기존 저장소 기록은 실제 라벨 데이터로 R(2+1)D 단독 점수 평가를 했지만, 두 브랜치의 동일 입력 전체 Fusion E2E 비교를 했다는 근거는 없다. 실행 전 라벨 있는 입력·FP32 체크포인트·양 브랜치의 의존성 설치 여부를 확인해야 한다.
- 새 E2E 입력은 원본 영상 단위 proxy 라벨이며, 샷별 사람 검수 ground truth가 아니다. 본 측정은 버전별 2회, 16개 unique 샷이므로 정확도·분산은 탐색 결과로만 해석한다. 3회차는 사용자 지시에 따라 추가하지 않았다.
- 브랜치 전환은 현재 worktree의 기존 미추적 자료와 충돌할 수 있어 하지 않는다. 비교 브랜치가 현재 HEAD와 다르면 고정 소스 스냅샷에서 재현 가능한지 먼저 확인하고, 불가능하면 비교를 막는 구체 원인을 기록한다.
