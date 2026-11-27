# RWF-2000 그룹 분할 평가 및 오류 검토 계획

> 양자화 후보의 현재 label 근거와 official val 400개 재사용 제한은 [R(2+1)D label 평가](../reports/261127-04-r2plus1d-rwf-label-evaluation.md), 전체 gate와 통합 경계는 [양자화 결합 설계·연혁](../reports/261128-01-quantization-integration-and-experiment-history.md)을 참조한다.

작성일: 2026-10-27
상태: 단계 1·2 준비 완료; 새 그룹 split 재학습과 단계 3 비교는 대기

## 목적

RWF-2000 공식 train 1,600개에서 같은 원본 영상의 여러 클립이 train과 validation에 나뉘는 누수 위험을 줄이고, YOLO26 pose 규칙기와 R(2+1)D-18을 같은 validation 파일로 비교한다. 먼저 사람 검토가 가능한 파일별 오류 목록을 만들고, 누락과 오탐의 장면 유형을 확인해 다음 개선 실험을 정한다. 공식 held-out 400개는 threshold나 설정을 정하는 데 쓰지 않고, 설정을 동결한 뒤 한 번 평가한다.

## 선행 기록

- [비교 개요와 권장 순서](../reports/261026-01-model-comparison/261026-01-YOLO26-Pose-vs-R2Plus1D-18.md)
- [R(2+1)D-18 결정 및 split·threshold·held-out 원칙](../handoff/261019-04-r2plus1d-decision-handoff/DECISIONS-AND-NEXT-STEPS.md)
- [R(2+1)D-18 모델 구조와 입력 계약](../research/261019-01-r2plus1d-training/MODEL-STRUCTURE.md)
- [학습 이력 및 후속 실행 설정](../research/261019-01-r2plus1d-training/TRAINING-RECORD.md), [실행 작업 현황](../handoff/261020-01-r2plus1d-next-steps/TASKS.md)
- [A100 validation 결과와 개선 제안](../reports/261024-03-rwf2000-a100-training-report/RUN-REPORT.md)
- [YOLO26 pose RWF-2000 결과와 파일별 점수](../reports/261024-04-yolo26-pose-rwf2000-validation/261024-02-LOCAL-RESULTS.md)
- [이번 준비 및 로컬 재검토 기록](../reports/261027-01-rwf2000-review/261027-01-PREPARATION-REPORT.md)

## 학습 목적과 비교 대상

### R(2+1)D-18

- 목표: Kinetics-400 사전학습 `r2plus1d_18`로 RWF-2000 클립의 `violent` / `non_violent`를 분류한다.
- 입력 계약: RGB 16 frames, Kinetics native resize `[128, 171]`, center crop `112×112`, Kinetics mean/std.
- 기존 A100 run: head warm-up 3 epochs + fine-tuning, 당시 patience 5, validation 157건 처리. 이후 새 학습 기본 설정은 patience 2로 변경 기록됨. 재실행 때 실제 config를 결과에 남긴다.
- 기존 best checkpoint는 이전 random split으로 학습했으므로 새 grouped validation의 점수로 사용하지 않는다.

### YOLO26 pose 규칙기

- 목표: 사전학습 pose 모델의 사람 관절·추적 결과에 거리·접근·상대 반응 규칙을 적용해 같은 클립을 점수화한다.
- 기존 RWF 결과에서는 train에서 81개 규칙 조합을 고르고 validation을 평가했다. 새 실행에서도 선택은 grouped train에서만 하고, validation은 얼린 설정의 한 번 평가에 사용한다.
- 이전 설정은 validation 결과를 포함해 재선택하지 않는다. 선택 config, 모델 hash, manifest hash를 결과에 보존한다.

## 1·2단계 산출물 및 split 판단

- 기존 manifest는 1,600개 파일 중 train 1,440 / validation 160이다. 경로 1,600개가 모두 실제 영상에 있고 기존 YOLO 예측 경로 160개와 기존 validation 경로도 일치한다.
- 파일명에서 끝의 `_숫자.avi`를 제거한 stem을 원본 그룹의 대리 키로 사용했다. 기존 split에서는 765개 그룹 중 91개(해당 클립 454개)가 양쪽 split에 걸쳤다.
- [새 후보 manifest](../reports/261027-01-rwf2000-review/grouped-train-validation-manifest.jsonl)는 seed 42 `StratifiedGroupKFold(n_splits=10, shuffle=True)`의 첫 fold다: train 1,441 / validation 159, validation violent 79 / non-violent 80, 그룹 교차 0.
- 그룹 키는 파일명 기반 추정이다. 원본 영상 내용으로 stem 동등성을 검증한 것은 아니므로, 보수적인 누수 방지용 분할 후보로 기록한다.
- 기존 manifest와 과거 결과는 보존한다. 새 manifest로 학습/튜닝한 점수와 과거 random split 점수는 한 표에서 같은 조건인 것처럼 취급하지 않는다.

## 3단계 진행 조건

아래 조건을 모두 만족할 때 새 비교용 오류 검토를 시작한다.

1. **분할 동결:** 새 grouped manifest의 파일 경로, 라벨, split, seed, SHA-256을 기록한다. 이후 결과 생성 전에 split을 바꾸지 않는다.
2. **분할 내부에서만 모델 설정:** R(2+1)D-18은 grouped train으로 새 학습을 실행한다. YOLO 규칙은 grouped train에서만 선택한다. 두 모델 모두 validation을 학습·규칙 선택에 사용하지 않는다.
3. **공통 validation 목록:** 양 모델의 예측 경로 집합이 정확히 동일한 159개인지 확인한다. 파일이름 길이 문제는 안전한 별칭 경로로 해결할 수 있지만, 결과에는 원래 manifest 경로를 유지한다.
4. **완전한 파일별 결과:** 각 validation 항목에 정답 라벨, R(2+1)D 점수·예측·threshold, YOLO 점수·예측·config, 디코딩 상태를 저장한다. 실패 영상은 FN/FP에 넣지 않고 경로와 원인을 별도 기록한다. 실패가 남으면 완전 평가로 표시하지 않는다.
5. **오류 검토 화면:** R(2+1)D threshold에서 FN과 FP만 표시하고 TP/TN은 숨긴다. 두 모델 오류가 다른 항목도 식별할 수 있도록 YOLO 판정과 점수는 함께 표시한다. 사람의 관찰 메모는 모델 정답/예측을 덮어쓰지 않는 별도 필드로 저장한다.
6. **threshold 분리:** 오류 영상을 보는 동안 threshold를 바꾸지 않는다. 영상 검토 후 validation 점수로 threshold를 정하고, threshold별 recall·FPR·precision·PR-AUC를 함께 기록한다. held-out test는 threshold 선택에 쓰지 않는다.

현재 브라우저의 19개 오류 영상은 과거 checkpoint와 random split 기준이다. 장면을 익히는 진단용으로 볼 수 있지만, 이 파일만으로 grouped split 성능이나 최종 threshold를 판단하면 안 된다.

## 0.5 threshold의 출처

과거 R(2+1)D 평가에서 0.5를 쓴 이유는 학습 코드의 기본 고정값 (`r2plus1d_training/train.py`의 `--threshold`, 기본값 `0.5`)을 따랐기 때문이다. 이 값은 validation에서 최적화된 값도, 사용자가 정한 운영 목표도 아니다. 따라서 현재 오류 영상은 “기존 0.5 기준 오답”으로 표시한다. 다음 grouped run에서는 validation을 본 뒤 목표에 맞게 새 threshold를 정하고 그 선택 절차를 기록한다.

## 기대 결과 형태와 제안 목표

### 단계 3 결과물

- 파일별 공통 예측표: 경로, 원본 그룹, 정답, 두 모델 점수/예측, 오류 종류, 디코딩 성공 여부.
- 모델별 요약: confusion matrix, violent recall/precision, FPR, ROC-AUC, PR-AUC, threshold 및 선택 근거.
- FN/FP 영상 검토 화면과 항목별 사람 메모: 짧은 동작, 가림, 추적·관절 누락, 카메라/화질, 비폭력 몸짓(춤·포옹·장난·군중 상호작용) 등 관찰 태그.
- 실행 metadata: checkpoint/model hash, 코드 버전, manifest hash, split, 환경, threshold, 누락 건수.

### 제안 목표

- **필수 재현성 목표:** 그룹 교차 0, 두 모델의 평가 경로 완전 일치, 디코딩 누락 0. 누락이 남으면 누락 수·원인을 함께 제시하고 전체 표본 성능으로 표현하지 않는다.
- **R(2+1)D 개선 탐색 목표:** validation에서 violent recall 90% 이상을 만족하는 threshold 후보를 찾고, 그때의 FPR·precision을 함께 제시한다. 이는 이전 보고서의 예시 제안이며 아직 확정 운영 기준은 아니다. 후보가 여러 개면 목표 recall을 만족하면서 FPR이 가장 낮은 threshold를 선택하고 동률이면 threshold가 높은 값을 쓴다.
- **YOLO 개선 목표:** FN, 특히 score 0인 항목의 pose/track 실패와 상위 FP의 hard-negative 유형을 분리해 기록한다. 규칙 수정 효과는 grouped validation 같은 고정 목록에서 이전·이후로 비교한다.
- 위 목표가 만족되지 않으면 지표를 그대로 보고하고, validation 결과를 보고 난 뒤 조건을 바꾸어 성공으로 간주하지 않는다.

공식 held-out 400개 평가는 이 단계의 산출물이 아니며, grouped validation에서 설정과 threshold를 동결한 다음 별도 단회 평가로 수행한다.
