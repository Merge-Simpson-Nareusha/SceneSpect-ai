# 검증된 양자화 모델 Fusion 통합 계획

> **현재 상태 (2026-11-28):** 통합은 미시작이며 모델별 accuracy 기준 확정 및 Linux x86 runtime gate 이후 수행한다. 현재 Fusion 코드와 제안 결합 구조는 [결합 설계·연혁 보고서](../reports/261128-01-quantization-integration-and-experiment-history.md)와 대시보드 Mermaid를 참조한다.

- 작성일: 2026-11-25
- 목적: 정확도와 단독 runtime 이득을 모두 확인한 후보만 Fusion에 연결하고, 기존 출력 계약과 end-to-end 동작을 확인한다.
- 선행 계획: [정확도 판정](261125-01-quantization-accuracy-followup-plan.md) 및 [runtime 비교](261125-02-quantization-runtime-followup-plan.md)
- 전체 phase 순서 참조: [Fusion 양자화 실험 순서](261124-02-quantization-experiment-order.md) §3 Phase C

## 시작 gate

모델별로 아래가 모두 충족되기 전에는 Fusion 경로를 바꾸지 않는다.

1. 정확도 계획의 최종 판정이 `pass`다.
2. 목표 Linux x86 환경에서 FP32 대비 runtime 성능 이득이 반복 측정으로 확인됐다.
3. 변환 재현 정보, 모델 hash, 전처리·출력 계약이 기록됐다.

현 시점에는 세 후보를 조합한 실험도 Fusion ONNX runtime 교체도 이뤄지지 않았다.

## 단일 도메인 범위

이 계획은 **제품 경로 통합**만 담당한다. 재양자화, calibration, accuracy 기준 변경, 단독 속도 재측정은 소유하지 않는다.

| 단계 | 작업 | 산출물 | 완료 조건 |
|---|---|---|---|
| C1 | pass한 모델 하나를 feature flag 또는 명시 설정으로 Fusion 호출부에 연결 | `fusion/` 변경 및 단위 검증 | 기본 FP32 경로와 변환 경로를 선택 가능하고 출력 schema가 동일 |
| C2 | 같은 입력의 FP32 대 단일 후보 end-to-end 실행 | 5분 결과 JSON 3회 및 차이 보고 | 이벤트·점수·시간·메모리·오류 상태를 공통 입력으로 비교 |
| C3 | 통과 모델만 하나씩 누적해 조합 대조 | 조합별 JSON 3회 | 후보 하나 추가 때마다 이전 결과와 별도 비교, 실패하면 마지막 통과 조합으로 복귀 |
| C4 | 대표 장시간 입력 및 실제 Linux x86 환경 대조 | 장시간 보고 및 결정 기록 | 자원 한도·완료 상태·출력 계약 통과, 미측정 항목 명시 |
| C5 | 배포 패키징 판단 | model manifest·hash·requirements·rollback 기록 | 도입/보류/기각 결정과 재현 정보가 연결됨 |

## 위험과 중단 조건

- 단독 개선이 pipeline 병렬 실행 또는 메모리 동시 점유에서 사라질 수 있다.
- 실행 결과가 달라지거나 출력 schema가 바뀌면 다음 조합 단계로 진행하지 않는다.
- ARM64/amd64 에뮬레이션에서만 확인된 속도 개선은 제품 도입 증거로 보지 않는다.
- 모델 파일은 `runs/`의 로컬 파일 경로에 의존하지 않도록 manifest/배포 위치를 정한 뒤 연결한다.

## 도메인 분리

- accuracy JSON과 runtime 비교 JSON은 각각 선행 계획의 소유다.
- 이 계획만 `fusion/`, runtime requirements, 통합 테스트·end-to-end 산출물을 소유한다.
- 외부 배포, push, PR 생성은 별도 사용자 요청 전까지 범위에 포함하지 않는다.
