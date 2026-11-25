# W1 Wave 2 (계측자) — A0 → A1 → A2 측정 직렬 실행

**GOAL:** FP32 기준선을 5분 영상에서 3회 재현(A0)하고 모듈 단독 시간·메모리(A1)와 디코딩·전달 오버헤드(A2)를 측정해, 결과 JSON과 분석 메모를 남긴다. 측정은 한 번에 하나, 측정 락 사용.

선행: `briefs/00-common.md`, `briefs/W1-harness-env.md`, `harness/RUN-RECIPE.md`, `harness/DESIGN-A1-A5.md`, `harness/done.md` 를 읽는다. 소유 경로·금지 사항은 W1 브리프와 동일(`fusion/` 수정 금지, git 변경 금지, 기존 컨테이너·이미지·볼륨 수정·삭제 금지).

사용자 지시 해석(조정자 판단): "계속 진행"을 A0 실행 승인과 `merge-simpson_model-cache` 볼륨 **읽기 전용** 재사용 승인으로 본다. 그 외 다운로드·설치는 금지.

규칙
1. 각 측정 직전: `uptime` load average(1분)와 `docker ps`를 기록. 1분 load가 6 이상이면 최대 30분 대기(2분 간격 재확인) 후에도 높으면 측정하지 말고 `blocked`로 보고. 다른 사람 컨테이너는 건드리지 않는다.
2. 락: 하네스의 `mkdir` 락. 비정상 종료 시 락 해제 확인. 다른 워커가 측정 중이면 대기.
3. 첫 컨테이너 실행(A0 run1)에서 RUN-RECIPE의 미시험 항목(`/cache:ro`, `--network none`, tmpfs, `/out` 쓰기)을 검증하고, 실패하면 가중치 다운로드 없이 가능한 최소 수정(예: 캐시 마운트 방식)으로 고치되 `fusion/`은 수정하지 않는다. 고친 내용은 RUN-RECIPE.md에 기록. 3회 실패 시 중단·보고.
4. A0: pilot-5min, cache warm, run 1~3. 각 결과 JSON을 `results/`에 저장·검증하고, 기준선(`A0-fp32-baseline-import.json`)과 단계별 시간·peak 메모리를 비교한 표를 `results/A0-summary.md`에 쓴다(편차, 기준선과의 차이는 사실만).
5. A1: `DESIGN-A1-A5.md`대로 모듈 단독(CLIP+HSV / R(2+1)D / Whisper / YAMNet) FP32 실행 래퍼를 `harness/`에 구현해 pilot-5min로 측정(모델 로드 cold/warm, 처리 시간, RSS 피크). 각 3회. 결과 JSON + `results/A1-summary.md`.
6. A2: 단계별 디코딩·입출력 시간 대 단계 전체 시간 비율 측정(모델 호출 제거 또는 계측으로 분리), 3회. `results/A2-summary.md`에 "전달 오버헤드 비율(%)"과 판정(5% 미만이면 부차적) 기록.
7. A3~A5와 ONNX 추론 래퍼는 이번 범위가 아님(해당 설계 메모는 `done.md`에 현황만).
8. 한 단계가 실패하거나 결과가 기준선과 크게 다르면(단계 시간 ±20% 초과) 멈추고 원인 가설과 함께 보고. 숫자는 JSON에서만 인용.

완료: `harness/done-wave2.md`(한 일, 산출물, 핵심 수치 5개 이내, 이상, 미확인), 최종 응답 15줄 이내. 조정자가 status.md를 갱신한다.
