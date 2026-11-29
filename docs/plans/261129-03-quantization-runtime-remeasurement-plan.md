# 배포 후보 runtime 재측정 계획

- 상태: 후속 계획 — 이번 작업에서는 실행하지 않는다.
- 작성일: 2026-11-29
- 후보 코드 설계: [무하락 기준판·static QDQ 효율 후보 설계](../research/261129-03-quantization-deployment-variants-design.md)
- 기존 실험 기준: [양자화 runtime 후속 계획](261125-02-quantization-runtime-followup-plan.md)

## 목적

정확도 gate에서 보류를 해소한 코드만 실제 배포 Linux x86 host에서 비교하고, 별도의 runtime 결과 페이지/dashboard에 측정 범위와 환경 지문을 기록한다. CPU/RSS 성능을 재측정하지 않고, 이 문서에서는 조건과 산출물만 정한다.

## 비교 대상

1. 정확도 무하락 기준판: 기존 Fusion backend (CLIP Transformers, R(2+1)D Torch FP32, YAMNet TF Hub, Whisper 기존 경로).
2. 효율 후보판: 기준판과 동일한 pipeline에 R(2+1)D static QDQ per-channel INT8 backend만 opt-in한 코드.

CLIP/YAMNet/Whisper 및 threshold/event gate를 이 비교에 섞지 않는다. 후보판의 code commit, ONNX model SHA-256, checkpoint SHA-256, calibration list SHA-256을 측정 전에 고정한다. model 파일이나 manifest가 빠지면 해당 run은 시작하지 않는다.

## 선행 정확도 gate

- 정확도 기준과 허용 오차는 성능 비교 전에 확정한다.
- 새 독립 검증 데이터의 source/camera/subject 단위 중복을 확인하고 manifest/hash를 고정한다. 이미 사용된 RWF official val을 새 후보나 threshold 선택에 재사용하지 않는다.
- 비교는 같은 입력·전처리·sampling·threshold와 같은 label order를 쓴다. Accuracy, balanced accuracy, violent precision/recall/F1, confusion matrix 및 FP32 score MAE/Pearson/decision flips를 함께 남긴다.
- “정확도 하락 없음” 조건을 하나라도 충족하지 못하면 efficiency 결과가 좋아도 배포 성능표에서는 `hold`로 둔다. score flip rate는 label accuracy의 대체값으로 사용하지 않는다.

## 실행 조건

- 대상: 실제 배포와 동일한 Linux x86 host, CPU model/ISA, 코어·스레드 제한, cgroup/RAM limit, Docker image digest를 기록한다.
- 동일한 code/config/input/model hash를 사용한다. cache 상태를 사전에 고정하고 cold start와 warm inference를 구분한다.
- 각 후보는 독립된 fresh process에서 순차 3회 실행한다. host load/CPU/RAM이 사전 gate를 넘거나 외부 부하가 생긴 run은 raw log를 보존하고 무효 사유를 기록한다.
- 입력은 고정 5분 validation pilot; 이후 제품 판단에 필요한 긴 영상은 separate E2E phase에서 다룬다.
- 재측정은 accuracy gate 통과 및 사용자/담당자 승인 뒤 수행한다. 이 계획만으로 실행하거나 deployment를 승인하지 않는다.

## 기록할 지표와 페이지

- 별도 결과 페이지: `docs/reports/261124-11-quantization-experiments/261129-04-runtime-comparison-dashboard.html`.
- stage별 latency와 전체 wall time은 timer 범위를 각각 명시해 분리한다. 측정 단위, 반복 중앙값·범위, 각 run raw 결과 링크를 표시한다.
- 프로세스 peak RSS, model file size, model load time, CPU utilization, failure/timeout, host load, OS/kernel, CPU ISA, Python/Torch/ORT/OpenCV 버전, thread settings, image/model/input hashes를 기록한다.
- 모든 수치는 `accuracy gate status`와 함께 보고한다. 단일 요약 score로 정확도와 속도를 합치지 않는다.

## 종료 기준

유효한 run이 버전별 3회 확보되고 raw JSON/log와 environment fingerprint가 빠짐없이 저장되며, 정확도 결과와 별도 runtime dashboard가 같은 code/model/input hash를 가리킬 때 측정을 완료한다. 정확도 gate 미통과, 환경 불일치, 반복 수 미달은 `hold`로 반환하고 임의 속도 우승자를 선정하지 않는다.
