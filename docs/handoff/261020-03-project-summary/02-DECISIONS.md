# 결정 이력 요약

## A. 모델 계획 (2026-10-15, `261015-03-confirmed-principles`)
- Late Fusion, 숏 내부 분석, 컷 간 ID 연결 금지
- 모델: PySceneDetect, YOLO26m-pose, BoT-SORT, YAMNet, Whisper large-v3-turbo
- 구간 단위 근거 기록, 신체 폭력/언어 위협 후보 분리
- 임계값·P_min 등은 미확정 (검증 후 결정)

## B. R(2+1)D 행동 모델 (2026-10-19)
- RWF-2000 단독 학습, Kinetics400 사전학습에서 시작
- 이진 분류 (violent / non_violent), 입력 16프레임 × 112×112
- RWF train 1,600 → 1,440 / 160 (seed 42), 공식 test 400 유지
- threshold는 validation에서 recall 우선, test는 1회만 평가
- 자체 17개 클립은 baseline 학습에 미사용

## C. 자체 데이터셋 (2026-10-19)
- 원본 단위 split: Train `NZxGYkV_-p0` / Val `0mJV2BFUrvc` / Test `riZyfarT8v0`
- Pose 정밀검토·댓글 수집·튜토리얼 편입은 제외 (※ pose는 D에서 재개)
- Shorts 3개는 화질 문제로 `uncertain`, 학습 제외
- AI 사전 라벨은 사람 승인 없이 정답 사용 금지

## D. YOLO26 pose 분류 테스트 (2026-10-20)
- yolo11n-pose 및 smoke probe 폐기, 관련 코드·가중치 삭제
- YOLO11과 대조하지 않음
- 판정기: 규칙 기반 확정 (학습 없음)
- 지표는 분류만 사용
- 데이터셋 승인·교차검증 관련 결정은 철회, **미해결 상태**로 복귀
- `uncertain`(화질저하 측정불가) 3개 처리 방침 미정
