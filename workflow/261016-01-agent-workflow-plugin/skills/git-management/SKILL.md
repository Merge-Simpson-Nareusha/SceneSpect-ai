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

루트 `AGENTS.md`의 쓰기 승인과 저장소 확인을 먼저 적용한다. 조사·계획 요청에서는 읽기 전용 Git 명령만 사용한다. 코드 수정은 작업용 브랜치에서 수행하고 `main`에서 직접 작업하지 않는다.

**새 worktree를 만들지 않는다.** `git worktree add`는 사용자가 명시적으로 요청할 때만 실행한다. 작업은 기존 작업 폴더(기존 worktree)에서 branch를 만들거나 전환해서 한다.

```text
1 작업 범위 = 1 branch, 기존 worktree 안에서 전환
```

- `main` 위에 새 branch가 필요하면 기존 폴더에서 `git switch -c <branch> <base>`를 쓴다. 미커밋·미추적 파일이 전환과 충돌하면 임의로 stash·삭제하지 말고 충돌 파일을 사용자에게 보고한다.
- branch 형식은 `<type>/#<issue>-<slug>`이며 branch/PR 검사는 `feature`, `fix`, `refactor`, `docs`, `chore`, `experiment`를 허용한다. PR 제목의 type은 branch type과 일치시킨다.
- task 시작 시 현재 branch, `HEAD`, `git --no-optional-locks status --porcelain --untracked-files=all`을 확인한다. 시작 시 index에 staged 변경이 있으면 해당 task의 커밋을 보류한다.
- 이미 task branch에 있고 작업 범위가 맞으면 재사용한다. 새 branch는 worktree가 깨끗하고 Issue 번호와 base를 확인한 경우에만 만든다. dirty 상태에서는 branch를 바꾸지 않는다. 현재 branch가 다른 작업 소유면 범위를 섞지 말고 보고한다.
- 이미 만들어 둔 별도 worktree에서 한 작업은 사용이 끝나면 기존 작업 폴더의 branch로 병합하고, 그 worktree는 `git worktree remove`(`--force` 없이)로 정리한다.
- 병렬 Agent 작업처럼 격리가 꼭 필요해 보여도 먼저 사용자에게 worktree 생성 여부를 묻는다.

## Commit

stage와 commit은 해당 Git 작업을 명시적으로 요청받았을 때만 진행한다. task 시작의 status를 기준선으로 사용하고, 승인 범위 안에서 이번 task가 변경한 경로만 명시적으로 stage한다. `git add -A`를 쓰지 않는다. 시작 전 변경과 섞였거나 동시 편집 여부가 불분명한 파일은 보류하고 보고한다. 시작 staged 변경이 하나라도 있거나 branch·`HEAD`가 시작 때와 달라지면 task 전체의 커밋을 보류한다.

Commit 전 `git status --porcelain --untracked-files=all`, staged 경로 목록, `git diff --cached`, `git diff --cached --check`를 확인한다. staged 경로가 task 허용 목록의 부분집합이고 검증이 성공한 경우에만 commit한다. 한 Commit에는 하나의 의미 있는 변경만 포함한다. 작업 관련 문서도 커밋 대상에 포함하며, 파일 유형만으로 제외하지 않는다. commit hook이 거부하면 `--no-verify`로 우회하거나 stage를 reset하지 말고 원인과 남은 상태를 보고한다.

메시지는 다음 형식의 한국어 한 줄로 작성한다.

```text
<타입>: <변경 대상> <변경 내용>
```

타입은 `feature`, `fix`, `refactor`, `test`, `docs`, `config` 중에서 선택한다. Agent명, Phase, Issue 번호, 진행 상태, `작업 완료`처럼 내용을 알 수 없는 표현은 넣지 않는다.

## Push와 hook

- 승인된 커밋은 현재 branch의 로컬 기록까지만 수행한다. `push`, PR 생성·수정, merge는 각각 사용자 요청이 있을 때만 한다.
- hook은 staged 변경과 commit 제목을 검증한다. 새 clone의 로컬 설정 변경이 승인된 경우에만 `bash tools/install-git-hooks.sh`를 실행한다. 다른 `core.hooksPath` 설정이 있으면 덮지 않는다.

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
