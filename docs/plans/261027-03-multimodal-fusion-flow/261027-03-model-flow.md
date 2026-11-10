# 멀티모달 폭력 후보 탐지 — 큰 흐름

기준일: 2026-10-27 · 갱신일: 2026-10-28 · 상태·검증 단계는 `261027-03-status.md`, 도식은 `261027-03-model-flow.mmd`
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
3. 시각 경로: 숏마다 프레임 16개 균등 추출 → R(2+1)D-18 점수 → 신체 폭력 후보 (변경 예정: 메타데이터 fps 기준 샘플 간격, `docs/plans/261104-01-frame-sampling-by-metadata-plan.md`)
4. 언어 경로: 전체 오디오를 모노 16 kHz WAV로 한 번 변환하고 샷 구간별로 잘라 Whisper+Silero VAD 전사
5. 샷별 Whisper와 시각 추론을 병렬 실행 (기본 CPU int8 Whisper + GPU 영상 모델)
6. 전사 구간은 샷 시작 시각을 더해 공통 영상 타임라인으로 복원
7. 영상 후보와 YAMNet 음향 패치의 겹침 `o` 계산 (같은 숏 안에서만)
8. `evidence_status`와 `transcript_span` 기록 → 후보 이벤트 JSON → 사람 검토 큐

## 3. 모달리티별 역할
| 모달리티 | 모델 | 산출물 | 권한 |
|---|---|---|---|
| 숏 분할 | CLIP ViT-B/32 + HSV 히스토그램 | 숏 구간 | 구조 제공 |
| 영상 | R(2+1)D-18 (확정) | 샷마다 균등 추출한 프레임 16개의 violent 점수 | 신체 폭력 후보 생성 (유일) |
| 음향 | YAMNet | 패치별 클래스 score | 부가 증거만, 단독은 `unverified_impact` |
| 언어 | Whisper medium + Silero VAD | 샷별 전사·원본 타임라인 구간 | `transcript_span`에 기록, 위협 후보 승격은 별도 규칙 적용 후 |
| 사람 | 검토자 | `review_status` | 최종 판정 |

## 4. 결합 규칙 (04 문서 유지)
- 영상 후보 있음, `o = 0` → `visual_only`
- 영상 후보 있음, `o > 0` → `audio_supported` (후보 유지 + 부가 근거)
- 음향만 있음 → `audio_only_unverified`, 후보 승격 금지
- 음향 미실행 → `audio_not_run` (YAMNet 구현 전 기본값, `visual_only`와 구분)
- 음향·언어는 신체 행동 후보를 만들지 않음. 단 2026-11-10부터 인터페이스(`events`)에는 `audio_supported`만 제시하고 나머지는 `suppressed_events`로 보류 (`docs/handoff/261110-04-audio-visual-gate-decision.md`, `--no-gate`로 해제)
- 점수 가중합·확률 평균 금지, 위협 발화와 신체 행동 자동 결합 금지

## 5. 출력
### 5.1 이벤트 1행 (`events[]`)
`shot_id`, `start_ms`, `end_ms`, `event_type`, `evidence_status`, `visual_score`, `audio_events`, `transcript_span`, `rule_ids`, `review_status=pending`
- `event_type`은 현재 `physical_violence_candidate` 한 종류다. 코드(`fusion/evidence.py`)가 기준이며, `261015-01`의 pose 기반 enum(`punch_candidate` 등)은 폐기
- `rule_ids`는 pose 규칙 재도입 시 사용, 현재 빈 배열
- `evidence_status`: `visual_only` / `audio_supported` / `audio_not_run` (YAMNet 구현 전에는 `audio_not_run`만 나옴)

### 5.2 파일 전체 구조 (`python -m fusion.run`이 쓰는 JSON, 2026-11-03 반영)
| 키 | 내용 |
|---|---|
| `video` | 입력 영상 경로 |
| `duration_ms` | 영상 길이 |
| `shots` | 숏 구간 목록 (`shot_id`, `start_ms`, `end_ms`) |
| `windows` | 숏별 R(2+1)D-18 점수 (`score`가 있는 구간) |
| `decode_failed_windows` | 디코딩 실패로 `score=None`이 되어 이벤트에서 제외된 구간 |
| `events` | 5.1의 이벤트 행 (threshold 이상인 구간만) |
| `settings` | `analysis_unit="shot"`, `speech_unit="shot"`, `threshold`, `yamnet` |

## 6. 문서와 달라진 점 (결정 반영)
- 영상 후보 생성: YOLO26m-pose+BoT-SORT+규칙 → **R(2+1)D-18 (확정)**. pose는 보류, 코드는 유지하되 흐름에서 호출하지 않음
- 숏 분할: PySceneDetect ContentDetector(27.0) → 브랜치의 CLIP+HSV 방식을 가져옴, 성능 테스트는 추후
- 2026-10-28: 영상 추론과 Whisper 전사를 샷 단위로 정렬. 전체 WAV는 한 번 만들고 샷 구간별로 잘라 전사하며, CPU Whisper일 때 두 경로를 병렬 실행
- Whisper를 CUDA로 설정하면 공유 VRAM 경쟁을 피하려고 영상 추론을 먼저 끝내고 Whisper를 실행
- 위협 발화 규칙(R-VERBAL): 사용자 수정 중, 이 문서에서는 자리만 둠
- Whisper: 문서 large-v3-turbo / 코드 현재 medium → 설정 한 줄 차이, 전환 시 기록
