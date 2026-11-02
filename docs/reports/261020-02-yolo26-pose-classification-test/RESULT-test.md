# Test 1회 평가 결과 (2026-10-20)

- 판정 방침: (a) 현재 규칙 그대로. 가림에 취약한 한계를 명시한다.
- 모델: `yolo26m-pose.pt`, 10fps, BoT-SORT
- 임계값: train(14클립)에서 격자 탐색한 best (`θd 0.4, θv 1.0, θr 0.5, θp 0.2, τ 1.0`). `TUNE-train.json`
- 평가: test 14클립 (원본 `riZyfarT8v0` 폭력 4/비폭력 3, `9JO_MciLlg4` 비폭력 7). 라벨은 전부 `ai_provisional`.

| 지표 | 값 |
|---|---|
| accuracy | 0.57 |
| precision | 0.375 |
| recall | 0.75 |
| F1 | 0.50 |
| ROC-AUC | 0.775 |
| confusion matrix | tp 3 / fp 5 / fn 1 / tn 5 |

## 해석
- 폭력은 4개 중 3개를 잡았다. 놓친 `riz-v-204-208`은 점수 0.03 (keypoint 부족).
- 오탐 5개 중 4개가 야간 보행 군중 영상이다. 임계값을 낮춘(느슨한) 설정과 군중 겹침이 맞물려 접촉으로 오인됐다. train 보행 영상에는 군중이 적어 이 약점이 탐색에서 드러나지 않았다.
- 폭력 4개·라벨 AI 임시·원본 2개라 예비 수치다. 이 수치로 임계값을 다시 조정하지 않는다.

## 주의
- 초기값 기준 train+test 16클립 예비 평가를 앞서 1회 본 적이 있다(`RESULT-prelim-train-test.json`). 이번 평가는 test 재선택 없이 train 선택값만 썼다.
