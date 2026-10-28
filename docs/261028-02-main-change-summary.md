# 261028-02 main 반영 변경 요약

기준일: 2026-10-28 · 위치: `/private/tmp/rwf2000-main-261027` (branch `main`)

## 코드
- 신규 반영(fusion worktree에서 복사): `fusion/`, `shot_split/`, `speech/`, `audio_events/`, `requirements-gpu.txt`, `tests/test_fusion.py`. (`speech/config.py-E` 백업 파일은 제외)
- `fusion/timeline.py`: `windows_in_shot(shot, window_ms)` 삭제 → `shot_windows(shots)` 추가. 각 숏의 `start_ms`/`end_ms`를 그대로 분석 구간으로 사용.
- `fusion/run.py`: `WINDOW_MS = 5000` 제거, `shot_windows(shots)` 사용. 출력 `settings`의 `window_ms`는 `analysis_unit: "shot"`으로 대체. `THRESHOLD = 0.5`는 변경 없음.
- `fusion/evidence.py`: 주석만 수정 (분석 구간=숏).
- `tests/test_fusion.py`: 5초 분할 테스트를 `test_analysis_window_is_whole_shot`으로 교체 (5초 초과 숏 비분할, 경계 이탈 없음 확인).

## 문서
- `docs/plans/261027-03-multimodal-fusion-flow/261027-03-model-flow.md`, `.mmd`: 통합 문서를 복사 후 숏 길이 기반 분석으로 갱신. 5초 윈도우 문구는 원본에도 없었음.
- 신규: `docs/261028-01-fusion-risks-and-open-items.md`, 본 문서.

## 건드리지 않은 것
- fusion worktree(삭제·수정 없음), 기존 파일 삭제 없음, `fusion/visual.py`(16프레임 균등 추출) 그대로.
