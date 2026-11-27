# W5 YAMNet B3.1 done (정확도 전용, 시간 지표 없음)

> 평균 score gate는 통과했으나 gate-flip 비율은 초과했다. 전체 연혁과 통합 gate는 [통합·연혁 보고서](../../../docs/reports/261128-01-quantization-integration-and-experiment-history.md)를 참조한다.

## 한 일
- 가중치: `runs/quantization/yamnet/yamnet-1`(SavedModel, 로컬 확보분, 다운로드 안 함). wav: `runs/quantization/yamnet/pilot-5min.wav`(16 kHz 모노).
- venv `runs/quantization/envs/W5/`(TF 2.20, tf2onnx 1.17, onnxruntime 1.32; `requirements.txt`).
- 변환: tf2onnx -> `yamnet-fp32.onnx`(15.3 MiB) -> ORT 동적 int8 `yamnet-int8-dynamic.onnx`(4.75 MiB). 변환 스크립트 `convert_onnx.py`.
- 평가: `eval_yamnet.py`(기준 = 같은 환경 TF FP32; 기준선 result.json과도 대조). 스키마 검증 PASS 2건.

## 산출물
- `docs/reports/261124-11-quantization-experiments/accuracy/yamnet/B3.1-onnx-fp32-run1.json`, `B3.1-onnx-int8-dynamic-run1.json`

## 핵심 수치 (JSON 인용)
- FP32 재현: 624패치 일치, 기준선 점수 |Δ| 평균 1.8e-6, 라벨 일치 100%. ONNX FP32는 TF와 사실상 동일(E4 |Δ| 평균 3.9e-8, 뒤집힘 0).
- int8 동적: E4 5클래스 |Δ| 평균 0.0030(95% 0.0025-0.0036, 최대 0.321), top-1 일치 92.1%, top-5 집합 일치 34.3%(겹침 82.1%).
- int8 동적 게이트(0.3) 뒤집힘 9/624 = 1.44% (양성 11 -> 8). 제안값: 평균<=0.02 통과, 뒤집힘<=1% 불통과.

## 실패·이상
- tf2onnx가 macOS TF 2.20에서 grappler `Cluster.Shutdown`에서 교착(2회 확인, 프로세스 kill). 가상 CPU cluster를 넘기는 우회로 해결(`convert_onnx.py`).
- 측정 락이 여러 번 잡혀 대기 후 변환·평가는 락 해제 상태에서 실행(변환 1회는 락 재획득 직후와 겹쳐 즉시 중단). OMP_NUM_THREADS=1.
- TFLite int8 후보는 만들지 않음(선택 사항, 미시도). 59클립 보조 평가 미실시.
- 패치 수 624는 기준선과 같고 기준선(amd64 Docker TF)과 로컬 arm64 TF가 일치.

## 조정자에게 요청
- 변환본 속도·메모리 측정이 필요하면 W1 하네스 큐에 `runs/quantization/yamnet/yamnet-int8-dynamic.onnx`(FP32 대조는 `yamnet-fp32.onnx`) 등록. 시간 결론은 내지 않았음.

## 사용자 확인 필요
- 합격 기준(제안값) 확정. 현 결과는 뒤집힘 1.44%로 경계 초과(int8 오차는 게이트 임계 0.3 부근 패치에 집중, 표본 양성 11개뿐이라 불확실).
