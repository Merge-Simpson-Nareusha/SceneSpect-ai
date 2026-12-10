# Agent Workflow Rules

이 폴더의 `skills/`가 작업 스킬의 원본이다. 저장소 루트 `AGENTS.md`에서 현재 단계의 스킬만 선택하며, 플러그인 설치 없이 원본을 읽을 수 있다.

## 포함된 스킬

- `workflow-start`: 작업 시작, 범위 확인, 필요한 문서 선택
- `development-execution`: Domain/Phase 분할, Agent 실행, 테스트, 반복 실패 처리
- `completion-handoff`: Phase 완료, 병합 전 확인, 통합 검증, 결과 반환
- `git-management`: branch(새 worktree 생성 금지), commit, merge, 금지 명령
- `output-summary`: 코드 변경 후 `한 일 / 하지 않은 일 (그 이유) / 실패한 일 (그 이유) / 검증 결과` 형식의 결과 출력

## 패키지 갱신

스킬이나 manifest를 바꾸면 manifest 버전을 갱신한 뒤 이 폴더에서 패키지를 다시 만든다. 기존 ZIP을 갱신하는 대신 새로 작성하므로 삭제된 스킬이 패키지에 남지 않는다.

```sh
python3 -m zipfile -c agent-workflow-rules.plugin README.md .claude-plugin skills
python3 -m zipfile -t agent-workflow-rules.plugin
```
