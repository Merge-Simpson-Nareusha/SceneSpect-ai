# 디스코드 전달용 요약 (미전송 — 전송 수단 없음)

**[Fusion 양자화 실험 · 이슈 #45]**
목적: Fusion CPU 병목(5분 영상 worker 356.7초, 최고 메모리 약 4.4 GiB)을 모듈별 양자화로 줄일 수 있는지 격리 실험. 우선순위 R(2+1)D-18 → CLIP ViT-B/32 → YAMNet (Whisper는 이미 int8).
브랜치: `experiment/#45-fusion-quantization` (worktree 없음, 단일 브랜치 공유)
데이터: pilot-5min(숏 1개), fight-30s(13숏, 컷 일치율), 보정은 RWF-2000 train 200개(validation 겹침 0)
환경: M5 호스트 + Docker linux/amd64 에뮬레이션, CPU 한도 4. 속도 결론은 실제 Linux x86 서버에서만.
진행: Wave1 병렬(W1 계측·환경 / W2 대시보드 / W3 R(2+1)D / W4 CLIP, 측정 없음) → Wave2 측정 직렬(A0–A5, 측정 락) → Wave3 조합·60분 대조·최종 보고.

**문서(저장소 기준 경로)**
- 계획: `docs/plans/261124-01-quantization-plan.md`, `docs/plans/261124-02-quantization-experiment-order.md`
- 작업 폴더: `tools/261124-02-quantization-experiments/` (개요 03, 페르소나 04, 실행 지시서 05, 병렬 오케스트레이션 06, status.md, handoff-log.md, briefs/)
- 결과 예약 경로: `docs/reports/261124-11-quantization-experiments/` (대시보드·최종 보고서 포함)
- 기준선: `docs/reports/261124-02-pilot-5min/`, 60분 `docs/reports/261124-03-cpu-1gb-full/`
- 결정 로그: `_wiki/decisions/2026-11-24-fusion-quantization-experiment-order.md`
원칙: test/val로 임계값·보정 선택 금지(#16), 한 번에 한 변수만 변경, 기존 `fusion/` 코드 미수정.
