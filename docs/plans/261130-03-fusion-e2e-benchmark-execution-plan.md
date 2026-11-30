# Fusion FP32·static QDQ 종단간 비교 설계

## 목표

사용자가 사용 권한을 확인한 YouTube 영상으로 폭력·비폭력 분류 품질과 Fusion 전체 처리 비용을 비교한다. 대상은 동일 R(2+1)D 가중치의 FP32와 `feature/#45-quantized-fusion-deploy` 정적 QDQ INT8 배포판이다.

## 표본과 권한 기록

- 영상 파일 합계 약 1 GB, 폭력·비폭력 각 약 0.5 GB를 목표로 하고 클래스마다 여러 원본을 구성한다. 가능하면 클래스별 클립 개수와 재생 시간도 균형을 맞춘다.
- 사용자가 확인한 사용 권한을 출처별로 기록한다. manifest에는 원본 URL/YouTube ID, 업로더·제목, 권한 근거, 취득 시각, 원본 시작·끝 시각, 라벨·라벨 근거, 출력 경로·크기·SHA-256, 오디오 포함 여부를 둔다.
- 원본 영상은 `data/261130-03-fusion-e2e-benchmark/raw/`에 로컬 전용으로 저장하고 Git에 포함하지 않는다. 편집·이어붙임이 필요하면 source-to-output 구간과 재인코딩 조건을 추가로 기록한다.
- 출처·라벨 증거가 불충분한 클립은 정확도 평가에서 제외한다. 데이터셋 해시를 실행 전에 고정하고 결과를 보고 threshold를 조정하지 않는다.

## 고정 비교 조건

- FP32 `deploy` 기준판과 static QDQ `feature/#45-quantized-fusion-deploy` 판은 가능하면 각 브랜치의 고정 commit에서 실행한다. 같은 R(2+1)D 학습 가중치 출처, 영상 샘플링·전처리, threshold 0.5, 오디오 보존, 동시 처리 수와 CPU thread 수를 사용한다.
- 각 판을 한 번 warm-up한 뒤 세 번 측정한다. 각 반복 쌍의 실행 순서를 번갈아 배치하고, 같은 manifest 항목별 결과를 짝지어 비교한다.
- 측정: accuracy, balanced accuracy, violence precision/recall/F1, AUROC; FP32 기준 점수 MAE/Pearson/0.5 판정 flip; E2E wall p50/p95와 Fusion stage 시간; peak RSS, CPU time/평균 사용률, GPU 사용률·VRAM, 모델 파일 크기.
- 기록 환경: OS·아키텍처, CPU/GPU, RAM, Python/Torch/ONNX Runtime, CPU thread 설정, 코드 commit, 모델 및 manifest SHA-256. 장비에 없는 GPU 측정은 0으로 추정하지 않고 `not available`로 남긴다.

## 실행과 판정

1. 두 고정 commit, 모델 파일·동일 가중치의 출처/해시, 실행 가능한 Fusion 경로와 라벨 자료를 점검한다.
2. 권한 있는 영상으로 입력 manifest를 작성·검증하고 두 클래스 균형 및 총 용량을 확인한다.
3. 두 판에 동일 실행 스크립트·입력·전처리·threshold·thread 설정을 적용해 warm-up 및 3회 반복한다. 원본 결과 JSON과 자원 로그는 날짜 포함 `docs/reports/` 아래에 저장하고 영상은 Git 제외한다.
4. 양자화 모델과 FP32의 label 성능·점수 보존·처리 비용을 별도 축으로 보고한다. 결측 지표, 실패 입력, 장비 차이는 명시하고 제품 배포 승인으로 확대 해석하지 않는다.

## 현재 확인된 제약

- 이 세션의 로컬 호스트는 macOS ARM64, Apple M5, RAM 16 GB이고 NVIDIA GPU는 확인되지 않았다. 따라서 이곳의 결과는 Linux x86/CUDA 서버 성능을 대표하지 않는다.
- 기존 저장소 기록은 실제 라벨 데이터로 R(2+1)D 단독 점수 평가를 했지만, 두 브랜치의 동일 입력 전체 Fusion E2E 비교를 했다는 근거는 없다. 실행 전 라벨 있는 입력·FP32 체크포인트·양 브랜치의 의존성 설치 여부를 확인해야 한다.
- 브랜치 전환은 현재 worktree의 기존 미추적 자료와 충돌할 수 있어 하지 않는다. 비교 브랜치가 현재 HEAD와 다르면 고정 소스 스냅샷에서 재현 가능한지 먼저 확인하고, 불가능하면 비교를 막는 구체 원인을 기록한다.
