# AGENTS.md

## 쓰기 승인과 저장소 확인

- 기본은 읽기 전용이다. 조사·계획만 요청받았거나 쓰기 범위가 불명확하면 결과와 결정은 채팅에만 남긴다. 방향 확정은 파일 변경이나 커밋 승인이 아니다.
- 쓰기 전에 대상 저장소의 절대 루트, remote URL, 현재 branch와 `HEAD`, 변경 경로, 작업 종류를 확인한다. `git -C <root>`로 대상과 현재 상태를 다시 확인하고, 실제 경로가 승인된 루트와 범위 안인지 확인한다. 불일치하거나 승인 범위가 불명확하면 멈추고 묻는다.
- 이미 명시적으로 요청받은 작업은 그 범위에서만 진행한다. 두 저장소 간 복사, Obsidian·설정 수정, branch·index·refs 변경, 커밋, push·PR·merge는 파일 편집 승인에 포함되지 않는다. 쓰기를 수반하는 스크립트와 도구에도 같은 규칙을 적용한다.
- `SceneSpect-ai`(로컬 `Merge-simpson`, remote `scenespect`)와 별도 `docs` 저장소(로컬 `SceneSpect`, remote `origin`)를 폴더명으로 구분하지 말고 해당 remote URL로 확인한다.

## 산출물 위치

승인된 산출물만 배치한다. 코드 저장소의 날짜 문서는 기존 파일명 관례를 따르고 루트에 날짜 폴더를 새로 만들지 않는다.

| 산출물 종류 | 위치 |
|---|---|
| 현행 운영·배포·복구 문서, API 계약과 스키마, 현재 코드 검증에 필요한 작업 문서 | 코드 저장소의 기존 관련 경로 (`docs/` 포함) |
| 완료된 계획·보고·인수인계·조사 등 코드 실행과 검증에 필요 없는 기록 | 별도 `docs` 저장소의 아카이브 후보. 목적지 분류와 이관은 별도 승인 |
| 데이터셋 메타데이터·스크립트 | `data/` (대용량 원본·클립은 로컬 전용) |
| 모델 체크포인트·실행 산출물 | `runs/` (로컬 전용) |
| 작업 규칙·스킬, 일회성 실행·준비 스크립트 | 각각 `workflow/`, `tools/` |
| 실행 코드와 테스트 | 기존 진입점·기능별 패키지·테스트 경로 |

- 아카이브는 대상 저장소의 `AGENTS.md`를 따른다. 현재 분류는 `meetings/`·`governance/`이며, 새 최상위 폴더를 만들지 않고 추가·삭제 시 `README.md` 색인을 갱신한다. 맞는 분류가 없으면 경로와 정책을 별도 승인받기 전까지 보류한다.
- 실행기·테스트·재현 도구가 읽는 입력과 fixture는 코드와 함께 두거나 의존 경로를 먼저 분리한다. 원본 영상·캐시·체크포인트·비밀값은 아카이브에 자동 복사하지 않는다. 문서라는 이유만으로 `.gitignore`에 넣지 않는다.
- 결정이 승인된 변경 범위에 포함될 때만 관련 문서를 갱신한다. 원본 로그·실패 기록은 소급 수정하지 않는다.

## 스킬 선택

현재 작업 단계의 스킬만 읽는다. 체크인된 `SKILL.md`가 기준이다. 플러그인이 설치되어 있고 현재 원본과 일치하면 해당 스킬을 호출한다. 설치되지 않았거나 일치 여부를 확인할 수 없으면 아래 원본을 직접 읽는다. 별도 docs 저장소나 플러그인 설치는 전제 조건이 아니다.

| 작업 상황 | 스킬 원본 |
|---|---|
| 작업 시작·범위·문서 선택 | [workflow-start](workflow/261016-01-agent-workflow-plugin/skills/workflow-start/SKILL.md) |
| 계획 분할·구현·테스트 | [development-execution](workflow/261016-01-agent-workflow-plugin/skills/development-execution/SKILL.md) |
| Phase 완료·통합 검증·결과 반환 | [completion-handoff](workflow/261016-01-agent-workflow-plugin/skills/completion-handoff/SKILL.md) |
| branch·worktree·commit·merge | [git-management](workflow/261016-01-agent-workflow-plugin/skills/git-management/SKILL.md) |
| 코드·설정 변경 후 결과 출력 | [output-summary](workflow/261016-01-agent-workflow-plugin/skills/output-summary/SKILL.md) |
