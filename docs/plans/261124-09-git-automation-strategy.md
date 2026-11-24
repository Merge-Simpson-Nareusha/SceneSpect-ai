# Git 작업 자동화 전략 제안

- 작성일: 2026-11-24
- 상태: **운영 방식 A 승인됨, 구현 중.** 자동 커밋·검증 hook을 승인받았으며 이 계획의 세부 경계와 branch 규칙을 적용한다.
- 목적: 작업 중 발견한 미커밋 변경을 사용자 데이터와 섞지 않고, 일관된 branch·commit·검증 규칙으로 자동 정리한다.

## 1. 권고안

**작업 완료 단계의 명시적 커밋 + 저장소 hook의 검증을 결합한다.** 사용자가 이 운영 방식을 선택했다. 자동 커밋의 트리거는 Git hook이 아니라 작업을 마무리하는 Codex/Agent 절차로 둔다. Hook은 이미 요청된 커밋의 품질만 확인하고, GitHub Actions는 PR 검증을 맡긴다. 아래의 파일 경계·branch 규칙은 구현에 사용할 기본 제안이며 설정을 바꾸기 전 최종 검토한다.

- 작업 완료 시 변경 파일을 분류하고, 이번 작업에서 만든 변경만 명시적으로 stage·검토·commit한다.
- 작업 시작 당시의 staged 파일은 절대 포함하지 않는다. 시작 당시 이미 변경된 파일은 기본 제외하며, 이번 작업 변경과 섞여 분리할 수 없으면 커밋을 멈추고 보고한다.
- 자동 push, merge, reset, clean, rebase는 하지 않는다.
- `.githooks/pre-commit`과 `commit-msg`는 공백·금지 파일·커밋 제목을 검사한다. Hook이 별도 `git commit`을 실행하지 않는다.
- 새 clone에서 hook 설치가 자동이라고 가정하지 않는다. 저장소 설치 스크립트로 `core.hooksPath`를 설정하고, 설치 여부를 확인한다.
- hook이나 commit이 실패하면 stage를 자동 reset하지 않는다. 실패 이유와 남은 staged 상태를 보고한다.

이 방식은 로컬 작업 디렉터리의 변경을 직접 다루므로 Actions보다 현재 문제에 맞고, hook만으로 자동 커밋을 시도하는 것보다 작업 범위를 명확히 남긴다. Git의 `pre-commit`은 `git commit` 실행 도중에 호출되고, `post-commit`은 commit 생성 후 호출되므로 둘 다 작업 완료 이벤트를 감지하는 안전한 대체재가 아니다 ([Git hooks](https://git-scm.com/docs/githooks)).

## 2. 현재 설정과 확인된 충돌

| 영역 | 현재 상태 | 결과 |
|---|---|---|
| 작업 규칙 | `AGENTS.md`는 `workflow/261016-01-agent-workflow-plugin/skills/git-management/SKILL.md`를 사용하도록 안내 | branch·commit 규칙은 있지만 자동 커밋 실행 단계는 없음 |
| 실험 지침 | `tools/261124-02-quantization-experiments/261124-03-experiment-overview.md`와 `261124-05-agent-runbook.md`가 commit·push·PR은 사용자 요청 때만 하도록 명시 | 이 작업 범위에서는 자동 커밋보다 명시적 사용자 요청이 우선됨 |
| Git hooks | 저장소 `.githooks/pre-commit`, `commit-msg`를 추가했고 현재 clone의 `.git/config`에서 `core.hooksPath=.githooks`로 설정 | 이 clone에서 hook 활성화. 전역 Git 설정은 변경하지 않음 |
| Git commit 설정 | `commit.*` 자동 동작 설정 없음. 사용자 이름·이메일만 설정 | Git 자체가 아니라 agent의 완료 규칙이 파일을 stage/commit함 |
| GitHub Actions | `.github/workflows/convention-check.yml` 하나. `pull_request`에서 branch·PR 제목·Issue 링크 검사, `contents: read` | 로컬 파일을 commit하는 workflow 없음 |
| branch 정책 | 기존 Git 지침은 `main` 직접 작업 금지, branch 1개당 작업 1개, worktree 생성은 사용자 요청 시에만 허용 | 현재 자동 branch 생성·격리 없음 |
| branch 검사 불일치 | Actions 허용 유형은 `feature`, `fix`, `refactor`뿐. 기존 branch에는 `docs`, `chore`, `experiment`도 있고 현재 branch는 `experiment/#45-fusion-quantization` | 현재 branch로 `main` 대상 PR을 만들면 convention check가 거부할 수 있음 |
| 현재 branch 설정 | `scenespect` remote 존재. 현재 `experiment/#45-fusion-quantization`은 upstream 미설정 | 최초 push 때 upstream 지정이 필요하며 자동 push를 추가할 근거는 없음 |
| 현재 작업 디렉터리 | 미추적 `data/261124-01-cpu-1gb/`, ZIP/DMG, 보고서용 ZIP, dashboard 스크립트가 남아 있음 | `git add -A`는 대용량·임시 파일을 잘못 포함할 수 있음 |

이전 커밋 작업 기록인 [`261112-02-git-commit-plan.md`](../plans/261112-02-git-commit-plan.md)는 주제별 commit, staged 파일 검토, 로컬 배포물·중복 ZIP 제외 사례를 보여 준다. 신규 자동화는 이 원칙을 이어받아야 한다.

## 3. 미커밋 변경의 경계

자동화 적용 시 아래 규칙으로 시작 상태와 작업 소유권을 구분한다.

1. **시작 시점 기록:** 현재 branch, `HEAD`, `git status --porcelain --untracked-files=all`을 저장하고 staged 변경, tracked 변경, untracked 파일을 각각 구분한다. 디렉터리 단위로 접힌 untracked 표시는 사용하지 않는다.
2. **이번 작업의 범위:** 작업이 만들거나 수정할 파일 경로를 작업 중 기록한다. 완료 시 시작 상태와 비교하되, 변경 파일명만 보고 소유권을 추정하지 않는다.
3. **시작 staged 변경:** 시작 시 index에 staged 변경이 하나라도 있으면 자동 커밋을 전부 보류한다. 기존 stage를 보존하면서 별도 파일을 commit하려면 임시 index 격리가 필요하지만, 첫 구현에서는 복잡한 index 조작을 피한다.
4. **stage:** 시작 시 staged 변경이 없을 때만 `git add -A` 대신 이번 작업의 명시적 파일 목록을 stage한다.
5. **충돌 파일:** 시작 시 이미 수정된 tracked 파일을 이번 작업에서도 수정했다면 자동 커밋하지 않는다. 기존 변경과 새 변경을 신뢰성 있게 나눌 수 없으면 사용자 검토 대상으로 남긴다.
6. **기존 untracked 파일:** 시작 시 존재했던 untracked 파일은 작업 범위에 다시 명시되지 않는 한 stage하지 않는다.
7. **자료·보안 검사:** `.env`, credential, checkpoint, 대용량 원본 영상, 로컬 실행 산출물을 제외한다. 문서는 문서라는 이유만으로 제외하지 않고 저장소 위치·날짜 규칙을 확인한다. 크기만으로 전체 문서를 제외하는 규칙은 만들지 않는다.
8. **검토 후 commit:** stage 목록이 이번 작업 목록의 부분집합인지 확인하고, `git diff --cached`, `git diff --cached --check`를 검토한다. 독립된 주제가 여러 개면 의미 단위로 나눠 커밋한다.
9. **커밋 직전 재확인:** branch·`HEAD`와 status를 다시 확인한다. 이번 작업 목록에 없는 변경이 새로 생겼거나 branch/`HEAD`가 바뀌면 자동 커밋을 멈춘다.
10. **동시 편집:** 사용자와 Agent가 같은 파일을 동시에 바꿨거나 변경 소유권을 판별할 수 없으면 해당 파일을 자동 stage하지 않는다. 분리 검토가 불가능하면 전체 커밋을 보류하고 보고한다.
11. **불확실하면 정지:** 시작 상태를 기록하지 못했거나 파일 소유권·민감도가 불분명하면 해당 파일은 커밋하지 않고 이유를 보고한다.

이 경계는 현재처럼 작업 시작 전에 만들어 둔 사용자 자료가 섞여 있는 저장소에서도 작업 파일만 커밋할 수 있게 한다. 기존 변경이 같은 파일에 들어 있는 경우에는 자동 분할을 시도하지 않는다.

## 4. branch 관리 제안

- `main`에서는 직접 작업하지 않는다. 이미 목적에 맞는 작업 branch에 있으면 그 branch를 사용한다.
- 새 branch가 필요한 경우, **시작 시 작업 디렉터리가 깨끗하고** 현재 branch가 `main`일 때만 명명 규칙에 맞춰 만든다. base는 확인된 `scenespect/main` 또는 사용자가 지정한 base로 한다. remote base를 최신화할 수 없거나 이슈 번호가 없으면 자동 switch를 멈춘다.
- 한 branch에는 하나의 작업 주제만 담는다. 현재처럼 Issue `#45` 양자화 실험을 진행 중인 branch는 그 작업 범위에서만 사용한다.
- 기존 지침대로 새 worktree는 자동 생성하지 않는다. 동시 작업 격리가 필요하거나 기존 dirty 상태 때문에 branch 전환이 안전하지 않으면 사용자에게 격리 방식을 제안한다.
- 커밋은 branch에 남긴다. push·PR·merge는 사용자가 명시적으로 요청한 경우에만 수행한다.
- convention workflow의 branch·PR 유형 목록을 실제 사용 유형과 맞춘다. 제안 목록은 `feature`, `fix`, `refactor`, `docs`, `chore`, `experiment`이며, 제목 유형도 branch 유형과 동일하게 검증한다. Issue 번호 규칙은 유지한다.
- branch가 해당 작업과 무관하거나 upstream·base가 불명확하면 자동으로 이름을 바꾸거나 다른 branch로 옮기지 않고 보고한다.

## 5. 통합 구성

### 작업 종료 절차

1. 현재 branch 및 시작 시 기록한 변경 목록을 확인한다.
2. 작업 산출물과 기존 미커밋 파일을 경로별로 구분한다.
3. 이번 작업의 독립된 주제별 파일만 stage한다.
4. staged diff, 날짜·저장 위치 규칙, 민감 자료·대용량 파일 포함 여부를 검토한다.
5. `git diff --cached --check`와 작업에 해당하는 요청된 검증을 수행한다.
6. 한국어 한 줄 규칙으로 commit한다.
7. 최종 status와 commit hash를 보고한다. push는 사용자가 명시적으로 요청한 경우에만 한다.

### 저장소 hook

- `pre-commit`: staged diff 공백 검사와 명시된 민감/대용량 파일 차단. hook 내부에서 파일을 stage하거나 commit하지 않는다.
- `commit-msg`: `<타입>: <변경 대상> <변경 내용>` 형식을 확인한다. 허용 타입은 `feature`, `fix`, `refactor`, `test`, `docs`, `config`다.
- 설치 스크립트: `git config --local core.hooksPath .githooks`를 설정한다. 현재 clone에는 `.githooks`가 저장소 로컬 설정으로 활성화되어 있고, 전역 Git 설정은 변경하지 않았다.
- GitHub Actions: 현재 PR convention check를 유지하고 branch/PR 허용 유형을 합의된 목록으로 정합화한다. 자동 commit 권한은 부여하지 않는다.

## 6. 선택 가능한 운영 수준

| 수준 | 동작 | 장점 | 제한 |
|---|---|---|---|
| **A. 경계 기반 자동 커밋 (권고)** | 작업 완료 시 이번 작업 파일만 자동 commit. 기존·모호한 변경은 보류. Hook은 검사만 수행 | 현재 dirty workspace에서도 비충돌 파일만 정리 가능 | 같은 파일에 기존 변경이 섞이면 일부 작업이 미커밋으로 남음 |
| **B. 깨끗한 시작에서만 자동 커밋** | 시작 시 staged/modified/untracked가 하나라도 있으면 자동 commit을 전부 건너뜀 | 경계가 가장 단순하고 오커밋 위험이 낮음 | 이 저장소처럼 기존 산출물이 자주 남으면 자동화가 자주 멈춤 |
| **C. 수동 commit + 동일 hook** | 에이전트는 검토된 파일 목록과 메시지만 준비하고 commit은 사용자가 실행 | 사용자 통제가 가장 큼 | 현재의 “완료 후 자동 커밋 누락” 문제를 해결하지 못함 |

**선택된 방식은 A**다. 시작 상태의 staged 파일은 자동 커밋에서 항상 분리하고, 같은 파일의 기존 변경은 자동 보류한다. 세부 경계와 branch 기준은 아래와 같이 적용했다.

## 7. 채택 후 적용 순서

1. 운영 수준과 branch 유형 목록을 확정한다.
2. `AGENTS.md`, Git 관리 skill, quantization runbook 간의 충돌 문구를 정리한다.
3. `.githooks/pre-commit`, `.githooks/commit-msg`, hook 설치 스크립트를 추가한다.
4. `.github/workflows/convention-check.yml` 허용 branch/PR 유형을 확정 목록에 맞춘다.
5. 시작 dirty 상태, staged 사용자 변경, 사용자 untracked 파일, 새 문서·코드, 큰 미디어 파일 사례로 검증한다.
6. 검증 결과와 최종 운영 규칙을 문서에 반영하고 설정 커밋을 만든다. push는 별도 요청 전까지 하지 않는다.

## 8. 사용자 선택

- 선택된 운영 방식: **A. 경계 기반 자동 커밋 + 로컬 검증 hook + PR convention 검사**
- 적용 중인 경계: 시작 staged 변경·기존 충돌 파일·동시 편집 파일은 자동 커밋을 보류한다. 커밋할 파일은 명시 stage한다.
- hook 검증: invalid title, ignored `.env`, staged whitespace를 거부하고 정상 commit을 허용하는 임시 저장소 smoke check를 통과했다.
- Actions는 branch·PR 제목 유형에 `feature`, `fix`, `refactor`, `docs`, `chore`, `experiment`를 허용하며 Issue 링크 검사를 유지한다. 권한은 `contents: read`다.
- 2026-11-24 사용자가 push를 명시적으로 요청했다. 현재 branch 전체 이력은 일반 push로 게시하며 force push·merge는 하지 않는다.

참고: [Git hooks](https://git-scm.com/docs/githooks), [Git `core.hooksPath`](https://git-scm.com/docs/git-config#Documentation/git-config.txt-corehooksPath)
