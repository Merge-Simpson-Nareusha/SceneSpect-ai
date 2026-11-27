# 양자화 후보 속도·메모리 비교 계획

> 2026-11-28 기준 실제 Linux x86 3회 gate는 미완료다. ARM64 단일 실행은 탐색값이며 최신 근거와 순서는 [결합 설계·연혁 보고서](../reports/261128-01-quantization-integration-and-experiment-history.md)에 정리했다.

## 현재 파일럿과 판정

2026-11-27 R(2+1)D local ARM64 1회: Torch FP32 video_score 53.09s / RSS 1074.7 MiB, ONNX FP32 60.68s / 939.5 MiB, static QDQ 45.45s / 746.1 MiB. Static 대 Torch는 stage time 14.4% 감소, RSS 30.6% 감소로 보였지만 반복 n=1이고 run 시작 load가 저장되지 않았다. 이는 탐색 결과라 25% 도입 기준이나 Linux x86 성능 결론에 쓰지 않는다. 원자료·상황은 [로컬 후속 실험 보고서](../reports/261127-05-local-quantization-batch.md)에 기록했다.

- 작성일: 2026-11-25
- 목적: 정확도 gate를 통과한 변환본이 동일 조건의 FP32보다 실제로 빠르거나 메모리를 덜 쓰는지 측정한다.
- 선행 계획: [정확도 판정](261125-01-quantization-accuracy-followup-plan.md)
- 기존 상세 절차: [R(2+1)D B1.2 계획](261124-13-quantization-next-steps-plan.md)

## 현재 확인

- 기존 A0/A0b와 A1–A5는 FP32 기준선·병목 대조 실험이다. 양자화본 실행 측정이 아니다.
- B1.1/B2.1/B3.1 JSON은 정확도 전용이며 실행시간이 없다.
- local-arm64 또는 local-amd64 에뮬레이션에서 얻은 시간은 목표 Linux x86 서버 성능 결론으로 쓰지 않는다.
- 모델 파일 크기 감소는 프로세스 RSS나 처리 시간 감소를 증명하지 않는다.

## 범위와 경계

**대상:** 정확도 계획에서 통과한 모델만. 현재 우선 후보 R(2+1)D static QDQ의 B1.2를 기존 계획대로 실행한다. YAMNet은 정확도 gate 통과 후 추가하고, CLIP은 기준 FP32와 accuracy gate가 먼저 안정된 경우에만 추가한다.

**측정:** Torch FP32, ONNX FP32, ONNX 양자화 변환본을 같은 Linux x86 호스트·입력·CPU 제한·스레드 설정에서 각각 3회 순차 실행한다. cold load, warm-up, steady-state 추론, 전체 단계 시간, 프로세스 RSS와 cgroup peak, 모델 파일 크기를 보존한다. 모델·입력 해시와 환경 지문을 결과 JSON에 기록한다.

**제외:** label 평가나 정확도 기준 변경, `fusion/` 교체, 동시 조합·60분 전체 파이프라인 평가는 하지 않는다.

## 수행 순서

| 단계 | 작업 | 산출물 | 완료 조건 |
|---|---|---|---|
| B1 | 타깃 Linux x86 호스트 사양·이미지·스레드 환경 지문 기록 | 환경 지문 JSON | CPU 모델/ISA, 런타임, 이미지 ID, 부하, thread env 포함 |
| B2 | 통과 후보에 대해 Torch FP32 ↔ ONNX FP32 ↔ 양자화 ONNX 단독 비교 | 모델별 3-run JSON 및 요약 | 공통 입력·전처리·출력 의미가 같고 결과 스키마 검증 PASS |
| B3 | 시간·메모리 이득과 반복 편차 비교 | 성능 비교표 | 중앙값·범위, 이득률, 노이즈 한계를 한 표에 기록 |
| B4 | 판정 | 모델 후보별 속도/메모리 결론 | 적어도 한 지표가 25% 이상 개선되고 관측 변동 한계를 초과하면 이득으로 판정; 아니면 도입 근거 부족 |

## 도메인 분리

- 정확도 결과는 변경하지 않고 입력으로만 사용한다.
- 실험 wrapper·성능 JSON과 요약은 이 계획의 소유 범위다.
- Fusion 경로 교체와 end-to-end 검증은 [통합 계획](261125-03-quantization-integration-followup-plan.md)으로 넘긴다.
- R(2+1)D의 B1.2 측정 세부는 `261124-13-quantization-next-steps-plan.md`에 있는 절차를 재사용한다. 이 문서는 YAMNet 추가 후보와 전체 gate 의존성만 정의한다.
