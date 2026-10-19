# R(2+1)D-18 학습 계획·실행 기록

## 현재 상태

- 상태: 학습 전 구조 확정 및 테스트 모델 준비
- 학습 완료 여부: 미실행
- GPU 검증: 미실행
- 고정 binary checkpoint 추론: 별도 baseline으로 기록됨
- baseline 결과: accuracy `0.7175`, macro-F1 `0.6957`, violent recall `0.4500`; 운영 통과가 아닌 탐색적 baseline

## 단계별 계획

| 단계 | 실행 | 산출물 | 통과 조건 |
|---|---|---|---|
| 0 | import, weight, 입력 shape 확인 | 환경 기록 | 모델 생성·forward 가능 |
| 1 | 8~32 clip overfit smoke | smoke log | loss 감소, NaN 없음 |
| 2 | classifier head-only fine-tuning | best/last checkpoint | validation 결과 산출 |
| 3 | 마지막 backbone block 해제 | 학습 config·로그 | head-only 대비 비교 가능 |
| 4 | 전체 fine-tuning | 최종 후보 checkpoint | 고정 validation 기준 통과 |
| 5 | calibration set threshold 선택 | threshold 기록 | test를 보지 않고 threshold 확정 |
| 6 | held-out test 평가 | metrics·confusion matrix | test 1회 평가 및 결과 보존 |

## 초기 실행 가정

- optimizer: AdamW 후보
- epoch: 최대 40, early stopping 후보
- seed: 42
- batch: 4부터 시작
- binary head면 `CrossEntropyLoss`, multi-label head면 `BCEWithLogitsLoss` 후보
- 정확한 loss·batch·epoch는 사용자 입력과 GPU smoke 결과 후 확정

## 실행 기록 템플릿

```text
run_id:
git_commit:
dataset_manifest:
checkpoint_source:
labels:
frames:
stride:
resize:
crop:
normalization:
optimizer:
learning_rate:
batch_size:
epoch:
device:
peak_vram:
throughput:
validation_metrics:
threshold_source:
test_metrics:
known_failures:
```

## 금지 사항

- R(2+1)D-18에 객체 탐지 결과를 연결하지 않는다.
- 무기 class 또는 무기별 action label을 이 전용 모델에 추가하지 않는다.
- test 결과로 threshold나 weight를 다시 선택하지 않는다.
- 공개 checkpoint의 model-card 성능을 자체 학습 성능으로 기록하지 않는다.
