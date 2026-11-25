# W1 Wave 2b (계측자) — A0 run2·3 재개 (이슈 #47)

**GOAL:** FP32 5분 영상 A0의 run2·run3를 측정해 run1과 합친 3회 편차(중앙값·범위)를 `results/A0-summary.md`로 남긴다. 이슈 #47의 "FP32 편차 확보"안이며, 측정 중 호스트 load를 기록해 편차의 원인 후보를 좁힌다.

먼저 읽기: `briefs/00-common.md`, `briefs/W1-wave2.md`(규칙 그대로 적용, 아래 변경만 우선), `harness/done-wave2.md`, `harness/RUN-RECIPE.md`. 소유 경로·금지 사항 동일(`fusion/` 수정 금지, git 변경 금지, 기존 컨테이너·이미지·볼륨 수정 금지, 다운로드·설치 금지).

변경 규칙
1. 측정 시작 조건: 1분 load < 6. 현재 호스트 load가 약 21이므로 2분 간격으로 확인하며 **최대 90분** 대기. 그래도 높으면 측정 없이 `blocked`로 보고(대기 로그 `runs/quantization/envs/W1/wait.log`).
2. 실행 중 **10초 간격으로 load average와 상위 CPU 프로세스 3개**를 `results/_raw/<run>/load.log`에 기록한다(측정 락을 쥔 동안만, 별도 가벼운 쉘 루프).
3. 다른 워커는 모두 종료된 상태다. 측정 락 외 다른 계측 작업이 없는지 확인 후 시작.
4. A0 run2, run3만 수행(run1은 있음). 규칙 8(±20%)로 멈추지 말고 **편차를 측정하는 것이 목적**이므로 3회를 끝까지 수행한다. 단 실패(rc≠0)는 3회 연속이면 중단.
5. `results/A0-summary.md`: run1~3과 기준선의 단계별 시간·peak 메모리 표, 중앙값·범위, 평균 load와 CPU 점유 상위 프로세스 요약, 편차 원인 후보(load 상관 등)에 대한 **사실만**. 결론 단정 금지.
6. A1·A2는 이번 범위가 아니다.

완료: `harness/done-wave2b.md`와 15줄 이내 보고. 숫자는 JSON/로그에서만 인용.
