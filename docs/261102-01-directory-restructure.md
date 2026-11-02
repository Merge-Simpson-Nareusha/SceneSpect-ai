# 디렉토리 재배치 기록 (2026-11-02)

루트의 날짜 폴더를 용도별 폴더로 옮겼다. 코드 패키지(`fusion`, `shot_split`, `speech` 등)와 `tests/`는 옮기지 않았다. 이력은 `git mv`로 보존했다. 위치 규칙은 `AGENTS.md`의 "디렉토리 구조와 산출물 위치"를 따른다.

| 이전 | 이후 |
|---|---|
| `261016-01-agent-workflow-plugin/` | `workflow/261016-01-agent-workflow-plugin/` |
| `261019-01-r2plus1d-training/` | `docs/research/261019-01-r2plus1d-training/` |
| `261019-02-violence-dataset/` | `data/violence-dataset/` (날짜 접두어 제거, 기존 로컬 `data/` 배치와 일치) |
| `261019-04-r2plus1d-decision-handoff/` | `docs/handoff/261019-04-r2plus1d-decision-handoff/` |
| `261020-01-r2plus1d-next-steps/` | `docs/handoff/261020-01-r2plus1d-next-steps/` |
| `261020-02-yolo26-pose-classification-test/` | `docs/reports/261020-02-yolo26-pose-classification-test/` |
| `261020-03-project-summary/` | `docs/handoff/261020-03-project-summary/` |
| `261020-04-rwf2000-prediction-categories/` | `docs/research/261020-04-rwf2000-prediction-categories/` |
| `261024-02-rwf2000-cpu-pilot-report/` | `docs/reports/261024-02-rwf2000-cpu-pilot-report/` |
| `261024-03-rwf2000-a100-training-report/` | `docs/reports/261024-03-rwf2000-a100-training-report/` |
| `261024-04-yolo26-pose-rwf2000-validation/` | `docs/reports/261024-04-yolo26-pose-rwf2000-validation/` |
| `261026-01-model-comparison/` | `docs/reports/261026-01-model-comparison/` |
| `261027-01-rwf2000-review/` | `docs/reports/261027-01-rwf2000-review/` |
| `261027-02-RWF2000-GROUPED-VALIDATION-PLAN.md` | `docs/plans/261027-02-RWF2000-GROUPED-VALIDATION-PLAN.md` |
| `261027-03-multimodal-fusion-flow/` | `docs/plans/261027-03-multimodal-fusion-flow/` |
| `261027-04-gpu-upload-plan/` | 삭제 (필요 없어짐) |
| `261027-05-shot-split-report/` | `docs/reports/261027-05-shot-split-report/` |

## 처리 메모
- `261027-03`은 루트 사본이 최신(샷별 Whisper 반영)이라 `docs/plans/`에 있던 이전 사본(`model-flow.md/.mmd`)을 대체했다. 이전 사본은 git 이력에 있다.
- `261027-04-gpu-upload-plan`은 추적 파일과 `docs/plans/` 아래 미추적 사본(zip 포함)을 모두 삭제했다.
- `data/violence-dataset`은 기존 로컬 복사본이 있어 추적 파일만 그 위치에 맞춰 편입했다(`sources.json`은 경로가 갱신된 로컬본 사용). 원본 mp4·클립·review는 계속 `.gitignore` 대상이다.
- 갱신한 경로: `.gitignore`, `tests/test_review_workflow.py`, `build_clips.py`(repo root 탐색 `parents[3]`), 문서 상대 링크, `pose_rules/__init__.py` 주석, `AGENTS.md`.
- 실행 당시를 기록한 `FAIL.md`, `EXECUTION-RECORD.md`, `RUN-METADATA.json`, 보고서의 실행 명령은 과거 사실이라 이전 경로를 그대로 둔다. 위 표로 대응한다.
