# YOLO26 Pose와 R(2+1)D-18 폭력성 검출 비교

작성일: 2026-10-26
근거 범위: 저장소의 개발·실험 기록. 외부 자료와 새 평가 실행은 사용하지 않았다.

## 핵심 결론

현재 저장소의 RWF-2000 검증 기록에서는 **R(2+1)D-18이 YOLO26 pose 규칙기보다 우세하다.** R(2+1)D-18은 폭력 재현율 77.9%, 정확도 87.9%, ROC-AUC 0.951을 기록했다. YOLO26 pose 규칙기는 각각 51.3%, 60.6%, 0.692였다. 정밀도와 오탐률도 R(2+1)D-18이 더 좋았다.

이 결과는 최종적인 일대일 성능 판정으로 볼 수 없다. R(2+1)D-18 validation에서 폭력 클립 3개가 디코딩되지 않았고, YOLO 기록과 R(2+1)D-18 보고서의 validation 파일 경로 설명이 다르다. YOLO 보고서에는 train/validation 간 공통 파일명 stem 91개가 있어 원본 영상 단위 누수 가능성도 기록되어 있다. 공통 평가 영상과 원본 단위 분할을 확인한 뒤 held-out test에서 재평가해야 한다.

## 두 접근의 개발 과정

### YOLO26 pose: 사전학습 포즈 모델 + 수작업 규칙

초기에는 `yolo11n-pose`로 사람과 관절을 추출하는 보조 검토를 했다. 이후 결정에서 YOLO11 비교와 기존 smoke probe 사용을 제외하고, YOLO26 pose를 자체 폭력/비폭력 클립에 적용해 분류 지표를 내기로 했다. 이때 자체 데이터 라벨은 기록상 `ai_provisional` 상태로 남았다. [결정 및 계획](../261020-02-yolo26-pose-classification-test/DECISIONS-AND-PLAN.md)

YOLO26 pose는 폭력/비폭력 클래스를 직접 출력하지 않는다. `yolo26m-pose.pt`로 관절을 추출하고 BoT-SORT로 인물을 추적한 다음, 인물 간 손목·발목 거리, 접근 속도, 상대의 반응·이동량에 기반한 punch/kick/push 규칙으로 클립 점수를 계산한다. 학습은 없고 일부 임계값을 조정한다. 세부 규칙과 임계값은 AI 가정으로 기록되어 있다. [규칙 알고리즘](../261020-02-yolo26-pose-classification-test/RULE-BASED-ALGORITHM.md)

자체 클립 초기 평가에서는 폭력 4개 중 3개를 잡아 재현율 75%를 기록했지만, 오탐 5개 중 4개가 야간 보행 군중 영상이었다. 폭력 표본이 4개뿐이고 라벨이 임시 상태라 예비 결과로 명시했다. [초기 YOLO 평가](../261020-02-yolo26-pose-classification-test/RESULT-test.md)

이후 RWF-2000의 train/validation manifest로 81개 규칙 조합을 train에서 탐색하고 validation을 평가했다. 실행은 Mac CPU에서 수행했으며 1,440 train과 160 validation 영상이 디코딩됐다. `tau`는 탐색 격자에 없어서 기본값 1.0을 사용했다. [YOLO RWF-2000 실행 및 결과](../261024-04-yolo26-pose-rwf2000-validation/261024-02-LOCAL-RESULTS.md)

### R(2+1)D-18: Kinetics 사전학습 가중치 + RWF-2000 fine-tuning

설계에서는 torchvision `r2plus1d_18`의 Kinetics-400 사전학습 가중치로 시작해 RGB 16프레임을 `112×112`로 입력하고, 클립 단위 `violent`/`non_violent`를 분류한다. RWF-2000 공식 train에서 seed 42로 train 1,440 / validation 160을 나누고 공식 held-out 400개는 보존하는 계획이었다. head-only warm-up 후 전체 backbone fine-tuning을 하며, threshold는 validation에서 정하고 test로 재조정하지 않는 원칙을 세웠다. [모델 구조와 입력 계약](../../research/261019-01-r2plus1d-training/MODEL-STRUCTURE.md)

10월 20일에는 GPU·입력 smoke와 manifest 준비까지 확인했지만 실제 영상 학습은 진행되지 않았다. 당시 별도 third-party checkpoint baseline은 accuracy 71.75%, macro-F1 0.6957, 폭력 재현율 45.0%였으며 현재 학습 모델과 입력 조건이 달라 직접 비교하지 않도록 기록됐다. [학습 기록](../../research/261019-01-r2plus1d-training/TRAINING-RECORD.md)

10월 24일 CPU 파일럿은 무작위 초기화로 train 4개, validation 2개만 사용한 코드 확인용이었다. 기록 자체가 이 지표를 성능으로 해석하지 말라고 명시한다. 실질적인 학습 결과는 A100에서 Kinetics 사전학습 가중치를 사용해 warm-up 3 epoch 및 fine-tuning을 수행한 실행이다. [CPU 파일럿](../261024-02-rwf2000-cpu-pilot-report/RUN-REPORT.md) · [A100 학습 보고서](../261024-03-rwf2000-a100-training-report/RUN-REPORT.md)

## 현재 RWF-2000 검증 지표

| 지표 | YOLO26 pose 규칙기 | R(2+1)D-18 fine-tuned |
|---|---:|---:|
| 폭력 재현율 | 51.25% | **77.92%** |
| 폭력 정밀도 | 63.08% | **96.77%** |
| FPR | 30.00% | **2.50%** |
| 정확도 | 60.63% | **87.90%** |
| ROC-AUC | 0.6916 | **0.9510** |
| 혼동행렬 (TP/FP/FN/TN) | 41 / 24 / 39 / 56 | 60 / 2 / 17 / 78 |
| 평가 수 | 160 (폭력 80, 비폭력 80) | 157 처리 (폭력 77, 비폭력 80) |
| threshold | 1.0 | 0.5 |

출처: [YOLO 결과](../261024-04-yolo26-pose-rwf2000-validation/261024-02-LOCAL-RESULTS.md) · [R(2+1)D-18 결과](../261024-03-rwf2000-a100-training-report/RUN-REPORT.md)

운영점의 혼동행렬 기준으로 R(2+1)D-18은 처리한 폭력 사례 77개 중 60개를 잡고 17개를 놓쳤다. 비폭력 80개에서는 2개를 오탐했다. YOLO는 폭력 80개 중 41개를 잡고 39개를 놓쳤으며, 비폭력 80개 중 24개를 오탐했다. 따라서 현재 기록만 보면 R(2+1)D-18이 폭력 누락과 오탐을 함께 줄였다.

## 비교 시 주의할 점

1. **평가 표본이 완전히 같다고 확인되지 않았다.** YOLO 보고서의 validation 160개는 manifest 설명상 train 폴더의 파일을 가리킨다. R(2+1)D-18 보고서에는 train Fight 24개와 validation `Val_Fight` 3개가 경로 길이 문제로 디코딩되지 않았다고 기록되어 있다. 같은 명목상의 manifest 계열이더라도 파일 경로 remap과 실제 표본 구성이 일치하는지 대조가 필요하다.
2. **R(2+1)D-18 수치는 폭력 3개 누락 후의 결과다.** 실제 처리 표본은 1,600개가 아니라 1,573개이며, 폭력 77 / 비폭력 80이었다. 보고서는 빠진 항목 없이 재실행하라고 제안한다.
3. **같은 원본 영상의 분할 누수 위험이 있다.** YOLO 보고서에서 `_숫자` 접미사를 제거한 파일명 기준으로 train/validation 공통 stem 91개를 확인했다. 파일명 추정만으로 중복을 확정할 수는 없지만 원본 영상 단위 group split 검토가 필요하다.
4. **held-out 400개 최종 평가 결과가 아직 없다.** 현재 비교는 train에서 선택한 설정과 validation 결과다. 둘 다 공식 held-out test 성능으로 오해하면 안 된다.
5. **이전 자체 데이터 결과와 RWF-2000 결과는 섞지 않았다.** 자체 데이터는 표본 수와 라벨 상태가 달라 별도의 예비 결과다.

근거: [YOLO 실행·표본·split 기록](../261024-04-yolo26-pose-rwf2000-validation/261024-02-LOCAL-RESULTS.md) · [R(2+1)D-18 디코딩 누락과 지표](../261024-03-rwf2000-a100-training-report/RUN-REPORT.md) · [held-out 평가 원칙](../../handoff/261019-04-r2plus1d-decision-handoff/DECISIONS-AND-NEXT-STEPS.md)

## 기록된 개선 제안

### 우선순위 1: 공정하고 재현 가능한 평가 구성

- 두 모델에 동일한 파일 목록과 정답 라벨을 적용하고, 디코딩 성공/실패 목록을 나란히 확인한다.
- R(2+1)D-18에서 경로 길이 때문에 누락된 Fight 클립을 짧은 안전 파일명으로 재배치해 모든 사례를 포함한다.
- 원본 영상, 장소, 출연자가 train/validation/test에 섞이지 않도록 원본 단위 group split을 확인한다. 같은 원본의 여러 클립이 다른 split에 들어가면 일반화 성능을 과대평가할 수 있다.
- 설정과 threshold를 validation에서 확정한 후 공식 held-out 400개를 한 번 평가한다. test 결과로 threshold나 가중치를 다시 고르지 않는다.

근거: [R(2+1)D-18 개선 제안](../261024-03-rwf2000-a100-training-report/RUN-REPORT.md) · [YOLO split 점검](../261024-04-yolo26-pose-rwf2000-validation/261024-02-LOCAL-RESULTS.md) · [자체 데이터 원본 확장 제안](../../../data/violence-dataset/records/TEST-DATA-ANALYSIS.md)

### 우선순위 2: R(2+1)D-18 미탐 감소

- 미탐 17개를 장면별로 확인해 짧은 동작, 가림, 카메라·촬영 조건 등 실패 유형을 기록한다.
- validation 점수로 재현율 목표(예: 90%)를 만족하는 threshold를 탐색하고 그때의 FPR·정밀도 변화를 함께 제시한다.
- 미탐 유형에 맞춘 temporal crop 또는 장면 증강을 비교하되, 변경 전후 재현율과 PR-AUC를 같은 validation에서 비교한다.
- A100 결과의 PR-AUC는 기존 산출물에서 확인되지 않아 재평가가 필요하다.

근거: [A100 결과와 개선 항목](../261024-03-rwf2000-a100-training-report/RUN-REPORT.md)

### 우선순위 3: YOLO pose 규칙기의 0점 미탐과 hard negative

- YOLO는 폭력 80개 중 39개를 놓쳤고, 그중 15개가 score 0이었다. 이 15개는 threshold만 낮춰서는 해결되지 않으므로 사람 추적 실패와 관절 누락, 규칙이 포착하지 못하는 동작을 확인한다.
- 비폭력 오탐 24개의 상위 점수 영상부터 확인한다. 거리·접근·상대 반응 규칙이 포옹·춤·장난·군중 상호작용에서 왜 발동하는지 파악하고 시간 순서·반응 조건을 보강한다.
- 자체 데이터 초기 평가에서는 야간 보행 군중이 주요 오탐이었다. 군중이 포함된 비폭력 hard negative를 데이터에 추가한다.
- YOLO pose는 2D 관절 기반이라 깊이를 알 수 없고, 가림·모션 블러·저화질·장면 cut에서 관절 또는 track ID가 끊기면 폭력을 놓칠 수 있다. 포즈만으로 폭력 의미를 직접 판정하지 않는 현재 구조의 한계다.

근거: [YOLO RWF 오류 분석](../261024-04-yolo26-pose-rwf2000-validation/261024-02-LOCAL-RESULTS.md) · [초기 군중 오탐](../261020-02-yolo26-pose-classification-test/RESULT-test.md) · [2D 포즈 한계](../261020-02-yolo26-pose-classification-test/RULE-BASED-ALGORITHM.md)

### 우선순위 4: 자체 데이터 라벨과 원본 수 보강

- 자체 데이터의 `ai_provisional`/`uncertain` 상태를 사람 승인 라벨과 대조하고 정식 평가 라벨을 확정한다.
- 현재 자체 Test는 원본 하나에서 나온 7개 클립 중심이어서 원본 특성에 민감하다. 폭력·비폭력이 모두 포함된 독립 원본을 추가하고 Test 원본 수를 늘린다.
- 자체 데이터의 폭력 영상은 격투·스포츠·시합 계열에 치우쳐 있고 포옹·춤·장난 같은 hard negative가 부족하다는 기록이 있다.

근거: [YOLO 결정 기록의 라벨·표본 한계](../261020-02-yolo26-pose-classification-test/DECISIONS-AND-PLAN.md) · [데이터셋 현황](../../handoff/261020-03-project-summary/04-DATASET-STATUS.md) · [Test 데이터 개선 기록](../../../data/violence-dataset/records/TEST-DATA-ANALYSIS.md)

## 권장 다음 순서

1. RWF-2000에서 두 모델이 실제 평가한 파일 목록을 비교하고, 누락된 폭력 영상과 경로 차이를 바로잡는다.
2. 원본 단위 group split을 확인하고 고정한다.
3. 두 모델의 검증 오류 사례를 공통 목록에 기록한다. R(2+1)D-18은 미탐 17개, YOLO는 0점 미탐 15개와 오탐 24개를 우선 검토한다.
4. R(2+1)D-18 threshold를 validation으로 조정하고 PR-AUC도 다시 저장한다. YOLO는 hard negative 및 규칙 보강 효과를 validation으로 확인한다.
5. 설정을 동결하고 공식 held-out 400개를 평가한다.
6. 별도로 자체 데이터의 사람 승인 라벨과 독립 원본을 늘려 도메인 일반화 여부를 확인한다.

## 조사 범위와 생략 항목

이 보고서는 저장소에 기록된 모델 개발 과정, RWF-2000 validation 결과 및 문서에 적힌 개선 제안을 모았다. 모델을 재실행하거나 새 지표를 계산하지 않았다. 외부 벤치마크 수치와 아직 수행되지 않은 개선 실험은 포함하지 않았다.
