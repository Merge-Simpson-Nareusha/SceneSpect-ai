# 로컬 양자화 후속 실험 배치 계획

> 완료 결과의 전체 맥락과 현재 Fusion/제안 결합 경계는 [결합 설계·연혁 보고서](../reports/261128-01-quantization-integration-and-experiment-history.md)를 참조한다.

- 작성일: 2026-11-27
- 요청: 독립된 후속 실험을 로컬 백그라운드 큐로 진행하고, 진행 JSON·status.md·dashboard.html·결과 보고서를 각 작업 단계와 연결한다.
- 실행 경계: 현재 환경은 Darwin arm64다. CPU 경쟁으로 측정값이 오염되지 않게 벤치마크는 직렬 실행하고, 각 조건은 계획된 최소 반복만 수행한다.

## 배치 작업과 순서

| 순서 | ID | 실험 | 조건·산출물 | 제한 |
|---:|---|---|---|---|
| 1 | A7 | R(2+1)D video_score 프레임 접근 비교 | 같은 pilot-5min frame index·FP32 checkpoint로 기존 frame별 seek와 단일 순차 decode를 한 쌍 측정. preprocessing/inference 분리, subclip 점수 parity 확인 | ARM64 탐색 측정 1쌍. Fusion 제품 코드는 변경하지 않음 |
| 2 | B1.2 | R(2+1)D runtime 파일럿 | Torch FP32, ONNX FP32, static QDQ를 같은 pilot-5min에서 각각 1회 실행 | local ARM64 방향성만. 반복 3회·Linux x86 gate를 대체하지 않음. dynamic int8은 accuracy flip 제안값 초과라 제외 |
| 3 | B2.0 | CLIP FP32 기준 재현 | fight-30s 같은 입력·W4 환경에서 FP32만 새 프로세스로 3회 실행, 컷 수와 시각 기록 | 양자화 후보·임계값을 바꾸지 않음. runtime 결론이 아니라 기존 13 vs 15 컷 차이의 재현성 확인 |

## 상태 연결

- 진행 원본: `docs/reports/261127-05-local-quantization-batch-progress.json`.
- 배치 실행기는 각 작업/조건 시작과 완료 때 JSON과 결과 보고서를 기록하고, `status.md`의 표시 구간을 갱신한 뒤 대시보드를 재생성한다.
- 실험 JSON은 기존 결과 스키마를 사용해 대시보드가 자동 집계한다. 실행 중 파일이 없으면 status에 `doing`, 생성·검증 후 `done`이 표시된다.

## 이번 배치에 포함하지 않는 제안

- YAMNet 59개 보조 평가는 기존 자료가 AI 임시 라벨이고, 해당 split도 모델·threshold 선택에 쓰인 이력이 있다. 후보 채택 판정에 유효한 새 독립 라벨이 없어 보류한다.
- R2+1D recall 목표(threshold) 탐색은 official val 400개를 이미 한 번 평가에 사용했고, 기존 checkpoint와 grouped validation 간 학습 누수 가능성이 있다. grouped train으로 새 checkpoint를 만들지 않고 threshold를 조정하지 않는다.
- CLIP int8 runtime은 FP32 기준이 안정적이고 정확도 gate가 해결된 뒤 진행한다.
- Linux x86 runtime 및 Fusion 통합은 현재 로컬 호스트에서 완료 처리할 수 없다.

## 중단·판정 원칙

- 한 실험이 실패해도 다음 독립 실험은 계속하되 실패 원인·마지막 상태를 progress JSON과 보고서에 보존한다.
- 파일을 덮어쓰지 않는다. 실패·중단된 작업은 수동 검토 후 새 run 번호를 쓴다.
- 로컬 ARM64 속도 결과는 제품 성능 근거로 승격하지 않는다. 최종 runtime 후보는 Linux x86에서 같은 입력·환경으로 최소 3회 검증한다.
