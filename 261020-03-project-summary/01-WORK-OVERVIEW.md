# 현재 작업 개요 (2026-10-20)

## 목적
- YOLO26 pose로 자체 제작 데이터셋을 test하여 **분류 성능 지표**를 산출·제시

## 대상 데이터셋
- 위치: `261019-02-violence-dataset/`
- 구성: 유튜브 원본 3개 → 4초 클립 17개 (폭력 8 / 비폭력 9)
- 라벨: 승인 상태 **미해결** (파일상 `ai_provisional` 14 / `uncertain` 3)
- `uncertain` = 화질저하로 폭력 성능 측정 불가 판정

## 사용 범위
- 사용: 분류 지표 (accuracy, precision, recall, F1, confusion matrix, ROC-AUC)
- 판정 방식: 규칙 기반 (`261020-02-.../RULE-BASED-ALGORITHM.md`)
- 미사용: 검출·추적 지표, 기존 smoke probe, yolo11n-pose

## 상위 맥락 (`261015-docs-model-plan-reprise`)
- 최종 구조: 다중 사전학습 모델 + 룰 기반 Late Fusion
- 포즈 모델: YOLO26m-pose (컷 단위 숏 내부 분석)
- 최종 판정: 사람 (자동 판정은 후보 제시까지)
- 사전학습 수치(COCO mAP 등)는 본 도메인 성능으로 인용 금지
