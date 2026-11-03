# 261103-01 업로드 관련 결정 기록

기준일: 2026-11-03 · 근거: 사용자 결정(세션), 대조 대상은 `secret-docs/261015-01`(구버전)·`261027-03-model-flow.md`(최신)·`fusion/` 코드

| # | 항목 | 결정 | 반영 위치 |
|---|---|---|---|
| 1 | `event_type` | 코드 기준 `physical_violence_candidate` 한 종류. `261015-01`의 `punch_candidate` 등 pose 기반 enum은 폐기 | `261027-03-model-flow.md` §5.1 |
| 2 | `evidence_status` | 코드 기준 `visual_only`/`audio_supported`/`audio_not_run`. `insufficient_visual`(pose 키포인트 부족용)은 R(2+1)D-18에는 해당 없음 | 〃 |
| 3 | `run.py` 출력 래퍼 | 문서에 `video/duration_ms/shots/windows/decode_failed_windows/events/settings`를 추가 | 〃 §5.2 |
| 4 | 삭제된 `261027-04` 계획 | 복구하지 않고 새 계획서로 대체. `261027-03-status.md`의 참조는 그대로 둠(소급 수정 안 함) | `docs/plans/261103-01-gpu-upload-plan.md` |
| 5 | Whisper | 코드 기준 medium 유지 | 계획서 §3 |
| 6 | 스모크 영상 | `data/1103test-folder/requirements-gpu.mp4` 1개 | 계획서 §2 |

`secret-docs/`는 로컬 전용이라 수정하지 않았다. 구버전 스키마와의 차이는 이 문서가 기록한다.
