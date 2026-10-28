# 멀티모달 폭력 후보 탐지 — 큰 흐름

기준일: 2026-10-27 (261028: 5초 고정 윈도우 제거, 숏 길이 기반 분석으로 갱신) · 상태·검증 단계는 `261027-03-status.md`, 도식은 `261027-03-model-flow.mmd`
기반 문서: `secret-docs/261015-docs-model-plan-reprise/261015-03-*`, `261015-04-*` (구조 따름, 아래 "문서와 달라진 점" 참조)

## 1. 방침
- 학습형 융합 없음. 모달리티별 독립 추론 → 결과 단계에서 규칙 결합(Late Fusion)
- 모든 결합은 공통 PTS 타임라인, 시간은 ms 구간(점 시각 금지)
- 숏 내부 분석만 수행, 컷 경계를 넘는 결합 금지
- 최종 판정은 사람(`review_status`)
- 모델 호스팅: 팀 JupyterHub 공유 폴더(`teammergedgsw/shared`)에 업로드 예정

## 2. 처리 순서
1. 입력 영상 → ffprobe로 PTS 복원
2. 숏 분할 → `shot_id`, `start_ms`, `end_ms`
3. 시각: 숏의 `start_ms`~`end_ms` 전체를 분석 단위로 R(2+1)D-18에 입력(고정 윈도우 없음, 숏 경계 밖 구간 없음) → violent 점수 → 신체 폭력 후보. 임계값 0.5는 기본 고정값이며 validation으로 정한 값이 아님
4. 음향: 모노 16 kHz → YAMNet 패치 구간 (부가 증거)
5. 언어: 같은 오디오 → Whisper 전사·발화 구간 → 위협 발화 후보 (별도)
6. 영상 후보 구간 V와 음향 패치 A의 겹침 `o` 계산 (같은 숏 안에서만)
7. `evidence_status` 기록 → 후보 이벤트 JSON → 사람 검토 큐

## 3. 모달리티별 역할
| 모달리티 | 모델 | 산출물 | 권한 |
|---|---|---|---|
| 숏 분할 | CLIP ViT-B/32 + HSV 히스토그램 | 숏 구간 | 구조 제공 |
| 영상 | R(2+1)D-18 (확정) | 숏 단위 violent 점수 (숏 길이 기반 분석) | 신체 폭력 후보 생성 (유일) |
| 음향 | YAMNet | 패치별 클래스 score | 부가 증거만, 단독은 `unverified_impact` |
| 언어 | Whisper | 전사·구간 | `verbal_threat_candidate` 별도 생성 |
| 사람 | 검토자 | `review_status` | 최종 판정 |

## 4. 결합 규칙 (04 문서 유지)
- 영상 후보 있음, `o = 0` → `visual_only`
- 영상 후보 있음, `o > 0` → `audio_supported` (후보 유지 + 부가 근거)
- 음향만 있음 → `audio_only_unverified`, 후보 승격 금지
- 음향 미실행 → `audio_not_run` (YAMNet 구현 전 기본값, `visual_only`와 구분)
- 음향·언어는 신체 행동 후보를 만들지도 취소하지도 않음
- 점수 가중합·확률 평균 금지, 위협 발화와 신체 행동 자동 결합 금지

## 5. 출력 (이벤트 1행)
`shot_id`, `start_ms`, `end_ms`, `event_type`, `evidence_status`, `visual_score`, `audio_events`, `transcript_span`, `review_status=pending`
(`rule_ids`는 pose 규칙 재도입 시 사용, 현재 비움)

## 6. 문서와 달라진 점 (결정 반영)
- 영상 후보 생성: YOLO26m-pose+BoT-SORT+규칙 → **R(2+1)D-18 (확정)**. pose는 보류, 코드는 유지하되 흐름에서 호출하지 않음
- 숏 분할: PySceneDetect ContentDetector(27.0) → 브랜치의 CLIP+HSV 방식을 가져옴, 성능 테스트는 추후
- 위협 발화 규칙(R-VERBAL): 사용자 수정 중, 이 문서에서는 자리만 둠
- Whisper: 문서 large-v3-turbo / 코드 현재 medium → 설정 한 줄 차이, 전환 시 기록
