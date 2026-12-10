---
name: completion-handoff
description: >
  This skill should be used when a phase or task is complete, when reviewing
  handoffs or failures before merge, when running integration verification, or
  when preparing the final result for the user.
metadata:
  version: "0.1.0"
---

# 완료·병합·결과 반환

## Worker 종료 조건

Worker는 다음 상태까지 만든다.

```text
승인 범위 내 수정 → 검증 → 변경사항 검토 → 잔여 변경 확인 → 결과 반환
```

다른 Domain의 코드와 충돌하면 임의로 재작성하지 않고 Head Agent에게 반환한다.

## Head Agent 마무리

모든 Worker 결과를 확인한 뒤 다음 순서를 따른다.

```text
Phase 결과 확인 → HANDOFF/FAIL 확인 → 승인된 통합 검증 → 남은 문제 확인 → 결과 반환
```

## 완료 시 승인 범위 유지

검증 통과는 stage·commit·push·PR·merge 승인이 아니다. 명시적으로 요청받은 Git 작업만 `git-management`에 따라 처리한다. PLAN 상태나 HANDOFF 등 문서 갱신도 승인된 경로에서만 수행한다. 승인되지 않은 결과는 채팅으로 반환한다.

완료 내용을 별도 결과 문서에 다시 복사하지 않는다. 진행 상태는 `PLAN.md`, 구현 범위는 `TASK.md`, 검증 결과는 `TEST.md`, Domain 간 요청은 `HANDOFF.md`, 반복 실패는 `FAIL.md`에 둔다.

## 사용자 결과 반환

완료된 경우 다음만 간결하게 요약한다.

- 수행한 작업
- 변경된 영역
- 검증 결과
- 남은 문제

해결하지 못한 문제가 있으면 막힌 작업, 막힌 원인, 확인된 상태, 사용자가 결정해야 하는 사항을 구분해 반환한다. 기존 문서를 그대로 반복하지 말고 결과 판단에 필요한 내용만 요약한다.

코드 또는 설정 변경이 포함된 작업은 최종 응답에 `output-summary` 원본 또는 원본과 일치하는 설치 스킬을 적용한다. 출력은 `한 일`, `하지 않은 일 (그 이유)`, `실패한 일 (그 이유)`, `검증 결과` 순서를 지킨다.
