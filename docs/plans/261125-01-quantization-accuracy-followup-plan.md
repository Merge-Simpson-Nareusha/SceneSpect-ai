# 양자화 후보 정확도 판정 계획

> 2026-11-28 최신 판정·실험 맥락은 [결합 설계·연혁 보고서](../reports/261128-01-quantization-integration-and-experiment-history.md)를 참조한다.

## 2026-11-28 최신 증거 보충

| 후보 | 최신 근거 | 현 판정 |
|---|---|---|
| R(2+1)D static QDQ | RWF official val 400개: accuracy .8575, violent recall .740, Pearson .99962, MAE .00505, flip 0/400. ARM64 B1.2는 1회만 측정 | config 임시 score gate 통과, 운영 recall 목표·사용자 기준 확정 및 Linux runtime gate 대기 |
| R(2+1)D dynamic int8 | RWF official val flip 5/400 (1.25%) | 임시 flip≤1% 초과 |
| CLIP dynamic int8 | fight-30s 후보 F1 최고 .857. FP32 14 cuts가 fresh process 3회 재현됐지만 과거 12 cuts와 차이 | 임시 기준 불통과, FP32 기준 환경 차이 원인 hold |
| YAMNet dynamic int8 | E4 mean \|Δ\| .0030, gate flip 9/624 (1.44%), 양성 11개 | 임시 flip 기준 초과 및 task label 부족 |

RWF 결과는 [전용 보고서](../reports/261127-04-r2plus1d-rwf-label-evaluation.md)에 있고 official val은 threshold/후보 선택에 다시 쓰지 않는다.

- 작성일: 2026-11-25
- 목적: 대시보드의 세 후보 중 실제로 허용 가능한 후보를 라벨 평가와 재현 가능한 기준으로 결정한다.
- 상위 계획: [양자화 전체 계획](261124-01-quantization-plan.md), [실험 순서](261124-02-quantization-experiment-order.md)
- 종속 작업: 이 계획 완료 전에는 runtime 속도 비교 대상이나 Fusion 적용 대상을 확정하지 않는다.

## 확정된 사실과 현재 한계

| 모델 | 현재 가장 좋은 기록 | 미해결 이유 |
|---|---|---|
| R(2+1)D-18 | static QDQ per-channel, 885개 겹치는 윈도에서 상관 0.9990, MAE 0.0071, 0.5 뒤집힘 7/885(0.79%) | 윈도들이 겹쳐 bootstrap 신뢰구간이 낙관적일 수 있고, 레이블 기반 AUC/recall 검증이 아님. 제안 기준도 미확정 |
| CLIP ViT-B/32 | dynamic per-channel + skip-tail, pilot 코사인 0.9907 | fight-30s의 로컬 FP32가 기존 보고서 13숏 대신 15숏을 생성. 후보 F1 0.857, 제안 기준 미통과. 플랫폼/디코딩 차이 원인 미확인 |
| YAMNet | dynamic int8 E4 평균 |Δ| 0.0030, 파일은 15.35→4.75 MiB | gate 뒤집힘 9/624(1.44%)로 제안 1% 초과, 기준 양성 11개뿐. 라벨 평가 미실시 |

## 범위

**이 Domain이 하는 일**

1. 제안 허용 기준을 사용자 결정사항으로 확정하거나, 확정 전에는 임시 기준으로 분명하게 표기한다.
2. CLIP의 기준 FP32 컷 결과가 달라진 원인을 같은 환경·같은 입력으로 분리한다. 기준선이 안정되기 전 CLIP 후보 통과 판정은 보류한다.
3. R(2+1)D·YAMNet을 포함해 사용 가능한 독립 validation label과 샘플 구성을 정하고, 후보별 정확도 지표와 불확실성을 보고한다.
4. 결과별로 `pass / hold / fail`과 사용한 입력·모델 해시·환경을 기록한다.

**이 Domain이 하지 않는 일**

- 추론 시간·RSS 측정, ONNX 실행 wrapper 구현
- Fusion 호출경로 교체, 모델 재학습·임계값 튜닝
- test split로 임계값이나 보정값 선택

## 실행 순서와 완료 조건

| 단계 | 작업 | 산출물 | 완료 조건 |
|---|---|---|---|
| A1 | 허용 기준·평가 split 확정 | 결정 기록 및 평가 manifest | 허용 하락 수치, 지표, split 출처가 기록됨 |
| A2 | FP32 기준 재현 확인(CLIP은 컷 수 차이 조사 포함) | `docs/reports/` 정확도 재현 결과 | 같은 입력·런타임에서 FP32 기준 반복 결과가 안정적이거나 불안정 원인이 명시됨 |
| A3 | 정답 label 기준 평가 | 모델별 accuracy JSON/요약 | R(2+1)D AUC/recall, CLIP 컷 precision/recall/F1, YAMNet gate precision/recall 등을 표본 수와 함께 보고 |
| A4 | 후보 판정 | 후보 표 및 dashboard 갱신 근거 | 세 모델별 pass/hold/fail, 미해결 위험, 재현 명령 기록 |

## 도메인 경계

- 결과 JSON과 평가 manifest는 정확도 산출물 디렉터리만 소유한다.
- 다음 [runtime 계획](261125-02-quantization-runtime-followup-plan.md)은 A4에서 통과한 후보만 속도 비교한다. 여기서는 runtime 실험을 실행하지 않는다.
- [Fusion 통합 계획](261125-03-quantization-integration-followup-plan.md)은 runtime 이득까지 검증된 후보만 받는다.

## 기존 자료

- R(2+1)D 후보 기록: `tools/261124-02-quantization-experiments/quant-r2plus1d/done.md`
- CLIP 변환·정확도 기록: `tools/261124-02-quantization-experiments/quant-clip/done.md`
- YAMNet 변환·정확도 기록: `tools/261124-02-quantization-experiments/quant-yamnet/done.md`
- 독립 RWF-2000 grouped validation 계획: `261027-02-RWF2000-GROUPED-VALIDATION-PLAN.md`
