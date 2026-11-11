---
name: git-management
description: >
  This skill should be used when creating or switching branches,
  preparing commits, merging work, checking Git state, or deciding whether a
  Git command is allowed under the repository workflow.
metadata:
  version: "0.1.0"
---

# Git 작업 관리

Git은 실제 코드 변경과 완료된 작업 단위를 기록하는 데 사용한다. `PLAN.md`와 `TASK.md`의 작업 구조를 Git 기록에 중복해서 쓰지 않는다.

## 시작과 격리

코드 수정 전 `git branch --show-current`와 `git status`를 확인한다. `main`에서 직접 작업하지 않는다.

**새 worktree를 만들지 않는다.** `git worktree add`는 사용자가 명시적으로 요청할 때만 실행한다. 작업은 기존 작업 폴더(기존 worktree)에서 branch를 만들거나 전환해서 한다.

```text
1 작업 범위 = 1 branch, 기존 worktree 안에서 전환
```

- `main` 위에 새 branch가 필요하면 기존 폴더에서 `git switch -c <branch> <base>`를 쓴다. 미커밋·미추적 파일이 전환과 충돌하면 임의로 stash·삭제하지 말고 충돌 파일을 사용자에게 보고한다.
- 이미 만들어 둔 별도 worktree에서 한 작업은 사용이 끝나면 기존 작업 폴더의 branch로 병합하고, 그 worktree는 `git worktree remove`(`--force` 없이)로 정리한다.
- 병렬 Agent 작업처럼 격리가 꼭 필요해 보여도 먼저 사용자에게 worktree 생성 여부를 묻는다.

## Commit

Commit 전 `git status`와 `git diff`를 확인한다. 현재 작업과 관련된 변경만 stage하고, 하나의 Commit에는 하나의 의미 있는 변경만 포함한다. 작업과 관련된 문서도 커밋 대상에 포함하며, 파일 유형만으로 제외하지 않는다.

메시지는 제목 한 줄 + 변경 파일별 개조식 목록으로 작성한다. 상세 형식, 브랜치 선택·스택 규칙, 자동 커밋 시점은 저장소 루트 `AGENTS.md`의 "Git 커밋·브랜치 관리"를 따른다.

```text
<타입>: <변경 대상> <변경 내용 요약>

- [코드|문서|설정|테스트] <경로>: <무엇을 어떻게 바꿨는지>
```

타입은 `feature`, `fix`, `refactor`, `test`, `docs`, `config` 중에서 선택한다. Agent명, Phase, Issue 번호, 진행 상태, `작업 완료`처럼 내용을 알 수 없는 표현은 넣지 않는다.

## Merge

`TASK` 완료와 `TEST` 통과를 확인하고, 충돌을 점검한 뒤 병합한다. 병합 후 통합 테스트를 실행한다. 다른 Agent의 branch, 작업 범위를 임의로 수정하지 않는다.

## 금지 명령

사용자 승인 없이 다음 명령을 실행하지 않는다.

```text
git push --force
git reset --hard
git clean -fd
git rebase
git branch -D
git worktree remove --force
```
