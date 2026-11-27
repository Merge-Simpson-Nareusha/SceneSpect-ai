# 로컬 양자화 후속 실험 배치

> 전체 현재/제안 Fusion 구조와 실험의 맥락·남은 gate는 [결합 설계·연혁 보고서](261128-01-quantization-integration-and-experiment-history.md)를 참조한다.

- 배치 상태: `done`
- 호스트: `Darwin arm64`
- 갱신: 2026-11-27T09:40:07+00:00
- 진행 JSON: `261127-05-local-quantization-batch-progress.json`

## 작업 상태

| ID | 실험 | 상태 | 상세 |
|---|---|---|---|
| A7 | video_score seek vs sequential decoder | done | parity exact; seek=54.44s sequential=27.10s |
| B1.2 | R2+1D local ARM64 runtime pilot | done | Torch FP32, ONNX FP32, static QDQ each measured once |
| B2.0 | CLIP fight-30s FP32 baseline repeat | done | cuts across three fresh processes: [14, 14, 14] |

## 완료 결과

- `A7-fp32-video-score-seek-pilot-5min-r01.json` — env=local-arm64, elapsed=54.4351s, stage=54.4351s; cuts=—, exact decoder parity=True
- `A7-fp32-video-score-sequential-pilot-5min-r01.json` — env=local-arm64, elapsed=27.1046s, stage=27.1046s; cuts=—, exact decoder parity=True
- `B1.2-local-ort-fp32-pilot-5min-r01.json` — env=local-arm64, elapsed=63.78s, stage=60.684s; cuts=—, exact decoder parity=—
- `B1.2-local-ort-int8-static-pc-pilot-5min-r01.json` — env=local-arm64, elapsed=48.523s, stage=45.448s; cuts=—, exact decoder parity=—
- `B1.2-local-torch-fp32-pilot-5min-r01.json` — env=local-arm64, elapsed=56.027s, stage=53.085s; cuts=—, exact decoder parity=—
- `B2.0-fp32-repro-fight-30s-r01.json` — env=local-arm64, elapsed=5.319s, stage=5.319s; cuts=14, exact decoder parity=—
- `B2.0-fp32-repro-fight-30s-r02.json` — env=local-arm64, elapsed=5.2705s, stage=5.2705s; cuts=14, exact decoder parity=—
- `B2.0-fp32-repro-fight-30s-r03.json` — env=local-arm64, elapsed=4.8681s, stage=4.8681s; cuts=14, exact decoder parity=—

## 핵심 비교

### A7: video_score 프레임 접근

- seek 54.44s → 순차 디코드 27.10s (50.2% 감소), 점수 parity=True, max |Δ|=0.0000.
- 57개 subclip·912개 요청 프레임에서 순차 방식은 9,000프레임을 읽었습니다. 한 쌍 측정이며 ARM64 탐색값입니다.

### B1.2: R2+1D local ARM64 runtime

| Variant | video_score (s) | RSS peak (MiB) |
|---|---:|---:|
| local-torch-fp32 | 53.09 | 1074.7 |
| local-ort-fp32 | 60.68 | 939.5 |
| local-ort-int8-static-pc | 45.45 | 746.1 |
- Static QDQ vs Torch FP32: stage 시간 14.4% 감소, RSS 30.6% 감소. 각 1회 측정이며 도입 gate 판정 아님.

### B2.0: CLIP FP32 기준 재현

- 3회 컷 수: [14, 14, 14]; 기존 보고 기준은 12 cuts (13 shots), 로컬 재현은 14 cuts (15 shots)입니다.
- 세 번 모두 컷 시각도 일치했습니다. 반복 불안정보다 환경/디코딩 기준 차이를 우선 조사해야 합니다.

## 해석 한계

- Local ARM64 results are exploratory and do not satisfy Linux x86 runtime gate.
- Official RWF-2000 val 400 has already been used once; this batch does not tune thresholds.
- YAMNet 59-clip labels are AI temporary labels; no new pass/fail claim will be made from them.
- Initial batch collectors recorded host_load_1m after each process; low-load start was checked, but its exact value was not saved. Treat B1.2 timings as noisy exploratory pilots.

## 실패 / 중단 기록

- 현재까지 없음.
