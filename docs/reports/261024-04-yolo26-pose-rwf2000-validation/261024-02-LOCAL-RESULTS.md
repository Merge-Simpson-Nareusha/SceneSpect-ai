# YOLO26 Pose 규칙 기반 RWF-2000 결과

## 실행 범위와 재현 정보

- 평가 실행: 로컬 Mac CPU, Python 3.12.0, PyTorch 2.14.0, Ultralytics 8.4.157 (MPS 사용 불가)
- 모델: `yolo26m-pose.pt`, SHA-256 `2fbf16367022256a226035695c5c389384c6706e8bb8ab8fcd0e7976f05443c4`
- 입력 manifest: `train-validation-manifest.jsonl`, SHA-256 `6d496ad7d8454306543babc81196adae1d244873802ea12f404e0470905f6b5b`
- manifest 구성: train 1,440개(폭력 720, 비폭력 720), validation 160개(폭력 80, 비폭력 80). 두 split 모두 `train/Train_Fight` 및 `train/Train_NonFight` 경로를 가리킵니다. 따라서 이 실행은 manifest에 지정된 1,600개만 평가했고 원본 `val/`의 400개는 사용하지 않았습니다.
- train에서만 81개 규칙 조합을 탐색하고 validation을 한 번 평가했습니다. 선택 설정은 `theta_d=0.9`, `theta_v=1.5`, `theta_r=0.5`, `theta_p=0.2`, `kp_conf=0.5`, `window_sec=0.5`, `push_frames=3`, `tau=1.0`, `target_fps=10`입니다. `tau`는 탐색 격자에 포함되지 않아 기본값 1.0을 사용했습니다.
- 전체 실행 명령:

  ```sh
  ./.venv/bin/python -u -c "from pose_rules.rwf2000 import run; run('261013-rwf-2000-data/extracted/RWF-2000','261020-01-r2plus1d-next-steps/train-validation-manifest.jsonl','261020-02-yolo26-pose-classification-test/models/yolo26m-pose.pt','261024-04-yolo26-pose-rwf2000-validation/run-local-cpu',device='cpu',cache_dir='261024-04-yolo26-pose-rwf2000-validation/run-local-cpu/pose_cache_pathsafe')"
  ```

- 영상 디코딩 실패: train 0/1,440, validation 0/160. 간헐적인 `not enough matching points` 경고가 있었으나 평가 실행은 완료됐습니다.
- 먼저 사용한 basename 기반 캐시에서 서로 다른 경로의 209개 basename이 충돌했습니다. 해당 결과는 `261024-04-INVALID-RESULT-cache-key-collision.json`으로 격리했고 지표에 사용하지 않았습니다. 최종 실행은 전체 경로 해시를 캐시 키로 사용했습니다. 이전 실행 순서상 각 basename의 첫 경로에 해당하는 캐시 1,391개를 옮기고, 두 번째 경로 209개를 다시 추론했습니다.
- manifest에서 `_숫자` 클립 접미부를 제거한 파일명 기준으로 train/validation 간 공통 stem이 91개였습니다. 같은 원본 영상의 여러 구간이 split을 넘나들 수 있다는 위험 신호로 보며, 파일명 기반 추정이므로 실제 원본 영상 중복 여부는 별도 확인이 필요합니다.

## Validation 지표

폭력을 positive class로 두고 `score >= threshold`를 폭력 예측으로 계산했습니다.

| 지표 | 결과 |
|---|---:|
| Violent Recall | 0.5125 (51.25%) |
| Violent Precision | 0.6308 (63.08%) |
| FPR | 0.3000 (30.00%) |
| TP / FP / TN / FN | 41 / 24 / 56 / 39 |
| Threshold | 1.0000 |
| Violent F1 | 0.5655 |
| Macro F1 | 0.6028 |
| PR AUC | 0.6919 |
| ROC AUC | 0.6916 |
| Accuracy | 0.6063 (60.63%) |

PR AUC는 결과 코드의 trapezoidal precision-recall 곡선 면적이며 average precision과는 다른 정의입니다. ROC AUC는 양성·음성 점수 쌍의 순위 비교로 계산했습니다.

## 성능 개선 인사이트

1. **미탐은 규칙 적용 범위와 임계값 문제를 나눠 다뤄야 합니다.** 폭력 80개 중 39개를 놓쳤고, 이 중 15개는 점수가 0입니다. 이 15개는 threshold를 낮춰도 잡히지 않으므로 사람 추적·관절 누락 사례를 확인하고 0점 영상에 대응하는 규칙/특징을 보완해야 합니다. 나머지 미탐은 train에서 recall 목표를 둔 threshold 선택으로 개선 여지가 있습니다.
2. **오탐에는 강한 hard negative가 있습니다.** 비폭력 80개 중 24개가 오탐이고, FP 점수는 1.007에서 4.334까지였습니다. 경계값 주변만 조정해서는 높은 점수의 비폭력 동작을 분리하기 어려우므로 상위 FP 영상을 검토해 비폭력 상호작용에서 punch/push 규칙이 발화하는 패턴을 찾고, 시간 순서나 대상 반응 조건을 hard negative 기준으로 보강하는 게 우선입니다.
3. **순위 분리력과 split 독립성을 함께 개선해야 합니다.** PR AUC 0.692, ROC AUC 0.692는 점수 분리력이 무작위 수준보다 높지만 개선 여지가 있음을 보입니다. threshold 조정만으로 해결하기 어렵기 때문에 pose 규칙 외 동작/장면 정보를 보완하고, 공통 stem 91개에 대해 원본 영상 단위 group split로 재평가해 성능이 같은 원본의 다른 구간에 의존하지 않는지 확인해야 합니다.

## 산출물과 한계

- `run-local-cpu/RESULT-validation.json`: validation별 라벨·점수·예측, 혼동행렬, 지표, 모델 및 manifest 해시
- `run-local-cpu/RUN-METADATA.json`: 실행 환경, split, 탐색 크기, 코드·입력 해시 및 재현 명령
- `run-local-cpu/pose_cache_pathsafe/`: 영상 경로별 고유 캐시 1,600개. 원본 AVI와 manifest는 수정하지 않았습니다.
- `261024-01-yolo26-pose-rwf2000-colab.ipynb`: Colab용 재실행 노트북
- `261024-03-reproducibility-bundle.zip`: 노트북, 규칙 코드, 실행 결과·metadata, pose 캐시 묶음
- `261024-04-INVALID-RESULT-cache-key-collision.json`: basename 캐시 충돌이 확인된 무효 이전 실행 결과(최종 지표에 미사용)

이 결과는 로컬 CPU 실행 결과입니다. 이전 Colab 실행은 긴 파일명 제약 및 런타임 재연결 문제로 validation 결과 저장까지 완료되지 않았으므로, Colab에서 동일한 결과가 생성·저장됐다고 주장하지 않습니다. 이 실험은 별도 400개 `val/` 폴더 평가도 포함하지 않습니다.
