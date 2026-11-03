# R(2+1)D-18 학습 계획·실행 기록

## 현재 상태

- 상태: 학습 전 구조 확정, 입력·환경 smoke 완료
- 학습 완료 여부: 미실행
- GPU 검증: 무작위 입력 batch 1 smoke 완료; 실제 데이터 학습 검증은 미실행
- 고정 binary checkpoint 추론: 별도 baseline으로 기록됨
- baseline 결과: accuracy `0.7175`, macro-F1 `0.6957`, violent recall `0.4500`; 운영 통과가 아닌 탐색적 baseline

## 단계별 계획

| 단계 | 실행 | 산출물 | 통과 조건 |
|---|---|---|---|
| 0 | import, weight, 입력 shape 확인 | 환경 기록 | 모델 생성·forward 가능 |
| 1 | batch·decode smoke | smoke log | loss 유한, 메모리·step 측정 |
| 2 | classifier head-only warm-up | 3-epoch checkpoint·MLflow log | validation loss 산출 |
| 3 | 전체 backbone fine-tuning | best/last checkpoint·MLflow log | warm-up 대비 비교 가능 |
| 4 | validation ROC 분석·threshold 선택 | ROC curve·ROC-AUC·threshold 후보 | test를 보지 않고 threshold 확정 |
| 5 | held-out test 평가 | metrics·confusion matrix | test 1회 평가 및 결과 보존 |
| 6 | 별도 pretrained checkpoint 비교 | 비교 run 기록 | 신규 Kinetics baseline과 분리 |

## 초기 실행 가정

| 항목 | 값 | 상태 |
|---|---|---|
| 데이터 | RWF-2000, train 1,600개를 stratified `1,440 / 160`으로 분리 | 사용자 확정 |
| held-out test | 공식 400개를 원본 라벨·분할 그대로 보존 | 사용자 확정 |
| labels | `violent` / `non_violent`; `uncertain`·`excluded`은 첫 RWF 학습에 적용하지 않음 | 사용자 확정 |
| 입력 | Kinetics native 16 frames, resize `[128, 171]`, center crop `112×112`, 공식 mean/std | 사용자 확정 |
| warm-up | head-only 3 epochs, AdamW, LR `1e-3` | (AI 가정) |
| fine-tuning | 전체 backbone, head LR `1e-4`, backbone LR `1e-5`, 최대 20 epochs | (AI 가정) |
| weight decay | `1e-4` | (AI 가정) |
| early stopping | validation loss, patience 5 | (AI 가정) |
| augmentation | 없음 | 사용자 확정 |
| batch | GPU smoke 결과 뒤 결정 | 사용자 확정 |
| threshold | validation ROC에서 recall 우선으로 결정; test 미사용 | 사용자 확정 |
| 기록 | config·metric·ROC·checkpoint·실패 건수를 MLflow에 기록 | 사용자 확정 |

## 2026-10-20 실행 근거

- 원격 환경: Python 3.8.10, PyTorch 1.9.0+cu111, torchvision 0.10.0+cu111, CUDA GPU 4×RTX 3090.
- GPU 무작위 입력 batch 1 smoke: finite loss, step 0.159초, peak VRAM 711 MiB, checkpoint 저장·재로드 성공. 실제 영상 학습 결과는 아니다.
- Train manifest: 공식 train 1,600개를 seed 42로 stratified split; train 1,440개(클래스별 720), validation 160개(클래스별 80), 누락 0개. Manifest SHA-256은 `6d496ad7d8454306543abc81196adae1d244873802ea12f404e0470905f6b5b`.
- 원격 환경에서 MLflow 미설치, `MLFLOW_TRACKING_URI` 미설정, PyAV 미설치. AVI 샘플 업로드가 실패해 실제 원격 decode·transform과 batch 2/4/8 측정은 미완료.
- 원격 unittest 및 로컬 `py_compile`, `git diff --check`는 임시 worktree에서 통과했다. 이는 이번 통합 후 재실행한 결과가 아니다.
- 상세 작업·실패 기록과 manifest/sample은 `261020-01-r2plus1d-next-steps/`에 보존한다.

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
