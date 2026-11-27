# 양자화 실험 잔여 작업 Goal 분할 및 순서

> 2026-11-28 통합 구조·실험 서사/근거는 [결합 설계·연혁 보고서](../reports/261128-01-quantization-integration-and-experiment-history.md), 시각화는 [대시보드](../reports/261124-11-quantization-experiments/dashboard.html)에 연결했다.

- 작성일: 2026-11-27
- 기준: `tools/261124-02-quantization-experiments/status.md`, `261124-05-agent-runbook.md`, 후속 정확도·runtime·통합 계획
- 활성 상위 Goal: 양자화 실험의 미완료 작업을 선행 순서에 따라 검증·실행하고, 결과와 상태를 기록해 다음 단계 및 차단 사유를 명확히 한다.

## 실행 페르소나

이번 세션은 기존 역할을 바탕으로, 실험 수행과 기록 책임을 분리해 적용한다.

- **조정자 (Conductor):** 다음 선행 가능 작업 선택, 승인 gate 확인, `status.md`와 인수인계 갱신. 현재 담당.
- **실험 수행자 (Experiment Runner):** 승인된 고정 프로토콜을 실행하고, 입력·모델 hash·환경·실패·원시 결과를 함께 보존. 이번 사이클은 RWF-2000 official val의 고정 threshold 정확도 평가.
- **정확도 감사자 (Accuracy Auditor):** 독립 라벨 split·평가 단위·기준값을 확인하고 과적합 또는 split 재사용 위험을 기록. 이번 결과의 판정 담당.
- **계측자 (Profiler):** 결과 JSON, 환경·실행 로그, 반복 횟수 검증. A3–A5 기존 측정물 감사에 적용.
- **성능·메모리 분석가 (Perf Analyst):** 검증된 결과만 중앙값·범위로 비교하고 우선순위를 기록. A6 적용.
- **기록관 (Recorder):** 승인된 산출물만 보고서·대시보드·handoff log에 반영하고 다른 작업 트리 변경은 보존.
- 한 사이클에는 한 작업·한 페르소나만 수행한다. `fusion/` 변경, 승인 없는 설치·다운로드, push·PR은 하지 않는다.

## Goals와 의존성

| 순서 | Goal | 선행 | 완료 조건 | 현 상태 |
|---|---|---|---|---|
| G0 | Phase A A0b·A3–A5 증거 감사·정리 | A1 | A0b 3회, A3 3회, A4 3회, A5의 load gate 유효 반복이 스레드별 3회 존재하고 스키마 검증 PASS | done |
| G1 | A6 분석 및 우선순위 결정 gate | G0, A0–A5 유효 반복 | 중앙값·범위, 유효 실행 조건, 환경 한계, 원래 순서와 충돌 여부를 보고서·상태표에 기록 | needs-user: Phase A 우선순위 선택 |
| G2 | 정확도 판정 선결사항 해결 | G1 | 제안 기준 확정 여부, 독립 label 평가 split 사용 여부, CLIP FP32 재현 기준이 결정되고 모델별 pass/hold/fail 산출 | 진행: R2+1D RWF official val 400개 평가 완료; 기준 확정·CLIP FP32 재현은 needs-user |
| G3 | 통과 후보의 Linux x86 단독 runtime 비교 | G2 | 실제 호스트 환경 지문 확보, FP32·ONNX FP32·통과 양자화본을 각 3회 측정하고 JSON 검증 | 대기: 호스트 확보 확인 전 실행 금지 |
| G4 | 정확도·runtime 통과 모델의 Fusion 통합 검증 | G3 | 모델별 gate 통과 후만 호출 경로 변경, 출력 계약 유지와 end-to-end 반복 확인 | 미시작, 선행 미완료 |
| G5 | 최종 종합·대시보드·결정 기록 | G4 또는 후보 전부 hold/fail 판정 | 모든 결과와 열린 결정 반영, 최종 보고서·대시보드·결정 로그 일치 | 미시작 |

## 이번 진행 결과와 중단 경계

- A0b 3회, A3 3회, A4 3회, A5 13개 결과(스레드별 3 valid runs + t1 r02 load gate 초과)를 `validate_result.py`로 확인했다. A5 t1 r04–r06은 실패 로그만 있고 r07로 유효 반복을 보충했다.
- A6 분석은 관측된 A2 디코딩 병목과 A4 메모리 회수 결과를 기존 양자화 우선안과 대조한다. 남은 사용자 결정은 다음 단계 우선순위다.
- 사용자 결정이 필요한 G1의 우선순위 및 G2 정확도 gate를 임의로 확정하지 않는다. 그 전에는 Bx.2 runtime 측정·Fusion 변경을 시작하지 않는다.
- Linux x86 성능 결론은 macOS의 `local-amd64` 에뮬레이션으로 대체하지 않는다.

## 2026-11-27 RWF 라벨 평가 후속

- 사용자 지시에 따라 남은 RWF-2000 공식 validation 라벨 400개(violent/non-violent 각 200)를 R2+1D ONNX FP32·dynamic int8·static QDQ 후보에 threshold 0.5 고정으로 한 번 평가했다. 재현 산출물과 지표는 `docs/reports/261127-03-r2plus1d-rwf2000-official-val-once.json`, 해석은 `docs/reports/261127-04-r2plus1d-rwf-label-evaluation.md`에 기록한다.
- Static QDQ는 제안된 Pearson/MAE/flip gate에 들어왔고 dynamic은 flip gate 초과. 이는 작업 기준으로 비교한 근거이며, 사용자 미확정 기준이므로 최종 도입 승인으로 간주하지 않는다.
- 이번 held-out 400개는 threshold 선택이나 후속 후보 재평가에 재사용하지 않는다. CLIP 컷 라벨과 YAMNet E4 라벨도 해결하지 않는다.
- 다음 순서는 G1의 성능 작업 우선순위 결정, G2 정확도 기준 결정, Linux x86 호스트 확보, 통과 모델 runtime, Fusion 통합이다. 선행 승인과 호스트가 확인되기 전에는 runtime·통합을 진행하지 않는다.
- 사용자가 로컬 탐색 실험을 지시해 별도 직렬 배치(A7 video_score decoder 1쌍, B1.2 R2+1D 후보별 runtime 1회, B2.0 CLIP FP32 기준 3회)를 시작한다. 이는 Linux x86 runtime gate나 최종 accuracy 판정을 대체하지 않는다. 진행 상태는 `tools/261124-02-quantization-experiments/status.md`와 `docs/reports/261127-05-local-quantization-batch-progress.json`에 연결한다.
- 로컬 배치 완료: 결과 해석과 환경 한계는 `docs/reports/261127-05-local-quantization-batch.md`; 대시보드는 실험 결과 74개와 기준선 1개를 표시한다. A7/B1.2/B2.0 결과는 저부하 시작 gate를 확인했으나, 저장된 load fingerprint는 실행 후 값이어서 성능 재현 측정에는 시작 시 load 기록을 보완해야 한다.

## 다음 재개 순서

1. G1에서 제시한 우선순위 선택을 반영한다.
2. 정확도 기준·label split·CLIP 기준 재현 결정을 기록한다.
3. 통과 후보만 Linux x86 runtime gate로 넘긴다.
4. runtime 이득이 확인된 모델만 Fusion 통합·종합 보고 단계로 넘긴다.
