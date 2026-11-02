# RWF-2000 R(2+1)D A100 학습 결과

- 실행일: 2026-10-24
- 장치: NVIDIA A100-SXM4-40GB (CUDA 사용 확인)
- 데이터: 전체 manifest 1,600행 (train 1,440 / validation 160)
- 실행: warmup 3 epoch + fine-tune 9 epoch, 최대 fine-tune 20 epoch, 당시 patience 5
- 종료: 검증 loss 개선 중단에 따른 조기 종료
- batch size: 8; workers: 4; Kinetics-400 사전학습 가중치 사용

## 데이터 처리

- 압축 해제 AVI: 2,000개 (train 각 800, val 각 200)
- manifest 경로 중 train `Train_Fight` 24개와 validation `Val_Fight` 3개가 Colab 경로 길이 제한으로 epoch마다 디코드되지 않아 제외됐습니다. train 1,416개, validation 157개가 처리됐습니다.
- 처리된 실제 클래스 수: train Fight 696 / NonFight 720; validation Fight 77 / NonFight 80.

## 최고 체크포인트 성능 (fine-tune epoch 4)

기존 학습 history에 저장된 점수는 threshold 0.5 기준입니다. validation에서 TP=60, FN=17, FP=2, TN=78로 복원했습니다. ROC AUC와 FPR은 history에 기록되어 있고, 나머지 threshold 기반 지표는 이 혼동행렬로 계산했습니다.

| 지표 | 결과 | 기록 상태 |
|---|---:|---|
| Violent Recall | 0.7792 (77.92%) | history 기록 |
| Violent Precision | 0.9677 (96.77%) | TP/(TP+FP) 계산 |
| FPR | 0.0250 (2.50%) | history 기록 |
| TP / FP / TN / FN | 60 / 2 / 78 / 17 | recall·FPR·지원 클래스 수로 복원 |
| Threshold | 0.5 | 학습 코드의 당시 고정값 |
| Violent F1 | 0.8633 | 계산 |
| Macro F1 | 0.8774 | 두 클래스 F1의 평균 |
| PR AUC | 산출 대기 | 당시 history에 score별 확률이 저장되지 않았고, 현재 Colab 런타임은 연결 해제 상태라 체크포인트 재평가를 완료하지 못함 |
| ROC AUC | 0.9510 | history 기록 |
| Accuracy | 0.8790 (87.90%) | history 기록 |

검증 loss는 0.3904였습니다. **PR AUC만 기존 산출물에서 확인할 수 없었습니다.** 체크포인트 재평가 셀과 PR AUC 기록 코드는 노트북 및 학습 코드에 추가했습니다. Colab 런타임을 다시 연결한 뒤 마지막 `best.pt` validation 평가 셀을 실행하면 정확한 값을 저장합니다.

## 성능 개선 인사이트

1. **놓친 폭력 사례를 줄이기 위해 threshold를 validation에서 조정하세요.** threshold 0.5에서 폭력 77건 중 17건을 놓쳤지만 오탐은 비폭력 80건 중 2건이었습니다. validation 점수로 목표 recall(예: 90%)을 만족하는 threshold를 선택하고, held-out test는 threshold 선택에 쓰지 마세요.
2. **미탐 17건을 우선 분석해 학습 신호를 보강하세요.** 이 사례들의 장면 유형과 짧은/가림 동작 여부를 검토한 뒤, 놓친 유형을 반영한 temporal crop 또는 장면 증강을 비교하면 recall 개선 원인을 분리해 볼 수 있습니다. 같은 validation split에서 변경 전후 recall과 PR AUC를 함께 비교하세요.
3. **Fight 영상 디코딩 누락을 먼저 제거하세요.** 매 epoch train Fight 24개와 validation Fight 3개가 경로 길이 제한으로 제외됐습니다. 학습 데이터의 약 1.7%, validation 폭력 사례의 약 3.8%가 빠져 있어 결과가 전체 데이터 성능을 대표하지 않습니다. 짧은 안전 파일명으로 재배치해 누락 없이 재평가한 뒤 모델 개선 효과를 판단하세요.

## 재현 산출물 및 후속 설정

- `best.pt`: 최고 검증 체크포인트 (376,061,593 bytes)
- `history.json`: 전체 epoch 지표 및 decode failure 기록
- 학습 코드: `r2plus1d_training/`
- 실행 노트북: `261020-01-r2plus1d-next-steps/261024-01-rwf2000-r2plus1d-colab.ipynb`
- 체크포인트는 Colab에서 분할 다운로드 후 로컬에서 이어 붙였으며, SHA-256은 Colab 원본과 일치합니다.
- 새 학습 기본 early stopping patience를 **2회 연속 validation loss 비개선**으로 변경하고 `--patience 2`를 노트북 실행 명령에 반영했습니다. 이번 기존 A100 결과는 과거 실행 조건(patience 5)을 사용했으므로 소급 변경하지 않았습니다.
