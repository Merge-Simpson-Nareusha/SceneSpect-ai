# 개발자 전달용 결정사항

작성일: 2026-10-19
브랜치: `feature/261019-04-dataset-visualization`

## 확정

| 항목 | 결정 |
|---|---|
| 모델 입력 | Kinetics native `16 frames / 112×112` |
| 입력 tensor | `(N, 3, 16, 112, 112)` |
| Train source | `NZxGYkV_-p0` |
| Val source | `0mJV2BFUrvc` |
| Test source | `riZyfarT8v0` |
| Test 후보 분포 | 비폭력 3개 / 폭력 4개 |
| Pose 정밀검토 | 현재 제외 |
| 댓글 수집 | 제외 |
| 튜토리얼 영상 편입 | 제외 |
| Shorts 원본 타임라인 | `2.5–3.7초=violent`, `3.7–22.054초=non_violent` |
| 현재 Shorts clip 3개 | 모두 `uncertain`, 학습 Manifest에서 제외 |

## 현재 상태

- 후보 clip 17개는 파일 검증과 split 구조 검사를 통과했다.
- Shorts 원본 타임라인은 사용자가 확인했지만 현재 추출 clip 3개는 화질 문제로 모두 `uncertain`이다.
- 나머지 14개 clip은 아직 `ai_provisional`이며 사람 승인 전이다.
- 최종 validation은 라벨 승인 전이므로 `blocked_or_failed`다.

## 개발자 다음 작업

1. 사람이 17개 후보 clip의 라벨과 경계를 승인한다.
2. 승인된 segment만 별도 출력 디렉터리로 재추출한다.
3. RWF-2000에서 Kinetics native 입력 transform으로 checkpoint smoke test를 실행한다.
4. 추가 독립 원본을 확보해 Test source를 늘린다.

## 금지

- AI 사전 라벨을 사람 승인 없이 학습 정답으로 사용하지 않는다.
- Val/Test에 같은 source group을 섞지 않는다.
- Pose 결과를 폭력 라벨로 사용하지 않는다.
