# R(2+1)D-18 모델 결정 및 실행 입력

## 확정된 모델 계약

| 항목 | 결정 | 상태 |
|---|---|---|
| backbone | torchvision `r2plus1d_18`, Kinetics-400 pretrained | 확정 |
| 입력 | RGB clip, 16 frames, resize `[128, 171]`, center crop `112×112`, Kinetics mean/std | 확정; tensor smoke 통과 |
| 출력 | clip-level binary `non_violent`, `violent` | 확정 |
| split | 공식 train에서 seed 42 stratified train 1,440 / validation 160; 공식 held-out test 400 보존 | 확정 |
| 초기화/학습 | head-only warm-up 3 epochs, LR `1e-3`; 이후 AdamW 전체 fine-tuning 최대 20 epochs, head LR `1e-4`, backbone LR `1e-5`, weight decay `1e-4`, validation-loss patience 5 | 확정 |

## 검증 결과 후 결정할 항목

- GPU smoke 측정으로 실제 학습 batch size를 선택한다.
- Validation ROC-AUC, recall, FPR을 보고 recall 우선 운영 threshold의 수치를 확정한다. Held-out test 결과는 threshold 선택에 사용하지 않는다.
- MLflow tracking URI와 artifact/checkpoint 저장 위치는 Jupyter 환경에서 확인 후 정한다. 현재 MLflow가 설치되어 있지 않고 URI도 설정되지 않아 미확정이다.

## 범위

이 모델은 RGB clip의 temporal action을 분류한다. 세부 행동 분류와 시간 구간 예측은 현재 실행 범위에 포함하지 않는다.
