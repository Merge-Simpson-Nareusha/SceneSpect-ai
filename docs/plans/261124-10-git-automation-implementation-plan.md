# Git 작업 자동화 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:executing-plans` to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 작업이 끝나면 작업 소유 파일만 자동 commit하고, tracked local hook과 PR 검사로 실수를 막는다.

**Architecture:** 완료 단계의 agent 규칙이 자동 커밋을 시작하고, 시작 시점 변경 목록과 명시적 파일 목록으로 범위를 제한한다. 저장소 hook은 staged 변경과 메시지를 검증하며, GitHub Actions는 PR convention만 확인한다. 자동 push·merge는 하지 않는다.

**Tech Stack:** Git, Bash, GitHub Actions YAML, 저장소 Markdown 규칙. 외부 패키지는 추가하지 않는다.

**Spec:** [`261124-09-git-automation-strategy.md`](261124-09-git-automation-strategy.md)

## Global Constraints

- `main`에 직접 commit하지 않는다.
- 시작 시 `git status --porcelain --untracked-files=all`, branch, `HEAD`를 기록한다.
- 시작 시 staged 변경이 있으면 자동 커밋 전체를 보류한다.
- 시작 전에 수정된 파일 또는 사용자와 동시에 편집한 파일은 자동 commit 대상에서 뺀다.
- `git add -A`, 자동 push, merge, reset, clean, rebase를 쓰지 않는다.
- commit 제목은 `<타입>: <변경 대상> <변경 내용>` 형식과 기존 타입 목록을 유지한다.
- docs·chore·experiment branch도 PR convention 검사에서 유효하게 한다.
- 새 worktree는 만들지 않는다. branch 전환은 깨끗한 worktree와 확인된 base·Issue가 있을 때만 한다.
- 저장소 문서는 `docs/plans/`, `docs/reports/`, `docs/handoff/` 위치와 `MMNN-` 날짜 규칙을 따른다.
- 사용자 승인 전 push와 원격 저장소 쓰기 권한을 추가하지 않는다.

## Review Focus

- 시작 시 staged 파일이 자동 커밋에 섞이지 않는가 — staged 시작 상태에서는 자동 커밋을 중단한다.
- 시작 전 untracked 디렉터리에 새 파일이 생겨도 기존 자료까지 포함하지 않는가 — `--untracked-files=all` 결과와 명시 경로를 비교한다.
- 동일 파일을 사용자와 agent가 함께 수정하면 안전하게 보류하는가 — 동시 편집·소유권 불명은 자동 stage하지 않는다.
- hook 설치가 전역 Git 설정을 바꾸거나 기존 `core.hooksPath`를 덮지 않는가 — 저장소 로컬 설정만 쓰고 다른 경로가 이미 있으면 중단한다.
- PR 허용 유형 변경이 commit 제목 규칙이나 권한 범위를 넓히지 않는가 — PR branch/title 정합성만 바꾸고 `contents: read`를 유지한다.

---

### Task 1: 작업 완료 시 자동 커밋 정책과 harness 문서 정리

**Files:**
- Modify: `AGENTS.md`
- Modify: `workflow/261016-01-agent-workflow-plugin/skills/git-management/SKILL.md`
- Modify: `workflow/261016-01-agent-workflow-plugin/skills/completion-handoff/SKILL.md`
- Modify: `tools/261124-02-quantization-experiments/261124-03-experiment-overview.md`
- Modify: `tools/261124-02-quantization-experiments/261124-05-agent-runbook.md`
- Modify: `tools/261124-02-quantization-experiments/261124-06-parallel-orchestration.md`
- Modify: `tools/261124-02-quantization-experiments/status.md`
- Modify: `docs/plans/261124-09-git-automation-strategy.md`

**Interfaces:**
- Consumes: 승인된 경계·branch 규칙은 `docs/plans/261124-09-git-automation-strategy.md`를 따른다.
- Produces: task 시작 기록, task 종료 시 허용 파일 stage, staged diff 검토, 한국어 commit, push 보류 절차.

- [x] `git-management`에 시작 상태 기록, staged baseline 보류, 파일 소유권 경계, branch 선택·정지 조건을 명시한다.
- [x] `completion-handoff`에 검증 완료 후 작업 파일만 자동 commit하고 hash·잔여 변경을 보고하는 단계를 추가한다.
- [x] `AGENTS.md`는 기존 skill 호출 흐름으로 이 동작을 적용하게 하고 중복 규칙을 만들지 않는다.
- [x] 양자화 문서의 “commit은 사용자 요청 시” 규칙을 자동 commit으로 정합화하되 push·PR·Issue 편집은 사용자 요청 전까지 유지한다.
- [x] 병렬 오케스트레이션은 worker의 Git 쓰기 금지를 유지하고, 조정자의 범위 기반 자동 commit 절차를 따른다.
- [x] `status.md`의 Z2 산출물 설명도 commit 자동화와 사용자 승인 대상(이슈 편집·push)을 구분한다.
- [x] 미커밋 경계와 현재 설정을 설명하는 전략 문서에 실제 구현 상태·설치 상태를 기록한다.
- [x] `git diff --check`와 경로 대조로 변경한 문서의 형식 및 링크를 확인한다.
- [x] 의미상 독립된 문서 정책 변경을 검토한 뒤 명시 경로만 commit한다.

### Task 2: 저장소 로컬 검증 hook과 설치 절차 추가

**Files:**
- Create: `.githooks/pre-commit`
- Create: `.githooks/commit-msg`
- Create: `tools/install-git-hooks.sh`
- Modify: `docs/plans/261124-09-git-automation-strategy.md`

**Interfaces:**
- Consumes: Task 1의 commit 메시지 타입과 staging 경계.
- Produces: `pre-commit`은 staged diff와 저장소의 알려진 local-only 경로를 검사한다. `commit-msg`는 기존 한국어 제목 형식을 검사한다. 설치 스크립트는 `git config --local core.hooksPath .githooks`만 설정한다.

- [x] `.gitignore`와 `AGENTS.md`에서 local-only 경로를 다시 확인하고, hook 차단 목록은 그 규칙에만 맞춘다. 문서·정상 보고서는 파일 유형만으로 막지 않는다.
- [x] `pre-commit`은 `git diff --cached --check` 실패 또는 알려진 금지 파일 stage를 거부하고, 자동 stage/commit은 하지 않는다.
- [x] `commit-msg`는 `feature|fix|refactor|test|docs|config` 유형과 한 줄 설명을 검사한다.
- [x] 설치 스크립트는 Git 저장소 내부에서만 작동한다. `core.hooksPath`가 비어 있거나 이미 `.githooks`인 경우만 설정하고, 다른 값이면 기존 설정을 덮지 않고 종료한다.
- [x] 스크립트 실행 권한을 설정하고, `bash -n`으로 shell 문법을 확인한다.
- [x] `/private/tmp`의 폐기 가능한 임시 저장소에서 hook smoke check를 한다: 정상 제목 통과, 잘못된 제목 거부, `.env` 추가 stage 거부, 이미 추적된 `.env` 삭제 허용, worktree별 설정과 다른 저장소 로컬 `core.hooksPath` 보존.
- [x] 임시 저장소에서 installer 실행 후 `git config --local --get core.hooksPath`가 `.githooks`인지 확인한다. 전역 config는 바꾸지 않는다.
- [x] 변경된 hook·설치 절차를 검토한 뒤 명시 경로만 commit한다.

### Task 3: PR branch 유형 규칙 정합화

**Files:**
- Modify: `.github/workflows/convention-check.yml`
- Modify: `docs/plans/261124-09-git-automation-strategy.md`

**Interfaces:**
- Consumes: 승인된 branch 유형 `feature`, `fix`, `refactor`, `docs`, `chore`, `experiment`.
- Produces: branch와 PR 제목에 동일 유형 집합을 적용하는 PR convention check.

- [x] branch regex와 PR title regex가 같은 유형 목록을 허용하도록 수정한다.
- [x] Issue 번호·slug·PR 본문 Issue 링크 검사는 기존 동작을 유지한다.
- [x] workflow 권한은 `contents: read`로 유지하고 push trigger나 commit step을 추가하지 않는다.
- [x] YAML 구조, regex 목록 동기화, `git diff --check`를 확인하고 명시 경로만 commit한다.

### Task 4: Git automation harness 통합 점검과 최종 정리

**Files:**
- Modify: `AGENTS.md`
- Modify: `workflow/261016-01-agent-workflow-plugin/skills/git-management/SKILL.md`
- Modify: `workflow/261016-01-agent-workflow-plugin/skills/completion-handoff/SKILL.md`
- Modify: `docs/plans/261124-09-git-automation-strategy.md`
- Modify: `docs/plans/261124-10-git-automation-implementation-plan.md`

**Interfaces:**
- Consumes: 완료된 hook, installer, branch 검사 및 문서 절차.
- Produces: 일관된 신규 작업 시작·완료 절차와 현재 machine의 hook 활성화 기록.

- [x] 현재 `core.hooksPath`를 설치 스크립트로 `.githooks`에 설정하고 local 설정으로 적용됐는지 확인한다.
- [x] 시작 staged 변경·사용자 untracked 파일·동일 파일 충돌은 완료 단계에서 보류하고, 정상 문서와 무시 대상 local artifact는 hook에서 각각 허용·거부하는 경계를 문서와 smoke check로 대조한다.
- [x] 초기 branch·HEAD·status와 완료 상태를 비교하고, 명시적으로 검토한 파일만 commit한다.
- [x] 최종 commit hash, hook 설치 상태, branch/upstream 상태, 보류 파일을 확인한다. Push는 별도 요청 때만 수행한다. 이번 작업은 사용자가 명시적으로 push를 요청했다.
- [x] 최종 검토에서 확인한 hook 설정 덮어쓰기·추적 파일 삭제 차단·동시 run 번호 충돌·개인 경로 고정 문제를 고치고 임시 환경에서 재검증한다.

## 작업 종료 조건

- 현재 저장소는 commit 완료 후에도 사용자 소유의 기존 미추적 파일을 그대로 남긴다.
- 활성 hook은 저장소 local 경로에 설치되어 있고, GitHub Actions는 PR 검증만 수행한다.
- 작업 지침·실험 runbook·현황 문서가 서로 자동 commit과 사용자 승인 게이트를 다르게 말하지 않는다.
- 자동 commit은 이번 작업의 명시적 파일 목록 외에는 포함하지 않는다. 자동 push는 없으며, 이번 branch push는 사용자의 별도 명시 요청에 따라 수행한다.
