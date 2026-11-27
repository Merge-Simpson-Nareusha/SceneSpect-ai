# R(2+1)D 양자화 후보 RWF 라벨 평가

> 전체 통합 구조·실험 서사와 이 결과 이후의 gate는 [결합 설계·연혁 보고서](261128-01-quantization-integration-and-experiment-history.md)에 연결했다.

- 작성일: 2026-11-27
- 역할: 정확도 감사자
- 실행 결과: `261127-03-r2plus1d-rwf2000-official-val-once.json`
- 재현 코드: `tools/261124-02-quantization-experiments/quant-r2plus1d/evaluate_rwf_official_val.py`

## 평가 범위

사용자가 승인한 남은 RWF-2000 라벨 자료 중 공식 held-out 400개(`val/Val_Fight`, `val/Val_NonFight`)를 현재 고정 ONNX 후보 세 개에 한 번 사용했다. 200 violent, 200 non-violent 모두 처리했고 디코딩 실패는 0건이다. manifest 경로·라벨 해시: `0f840c27f864d1abe8f9a0c68dc32078d61f6bfc65620e51eb3ca2ce2eb5ed61`.

threshold는 기존 0.5로 고정했다. 이 split에서 threshold/calibration을 조정하지 않았다. 같은 프레임 추출·전처리 입력을 세 ONNX 후보에 주고 clip별 최대 subclip 점수를 분류 점수로 썼다. CPU, PyTorch 2.14.0, ONNX Runtime 1.32.0, intra-op 2 threads다. 변환 모델 SHA-256은 JSON에 기록했다. 변환 원본 `best_randomsplit.pt`는 현재 작업 트리에 없으며, 변환 당시 경로와 해시 접두사는 `quant-r2plus1d/done.md`에 남아 있다.

## 라벨 기준 성능 (threshold 0.5)

| 후보 | Accuracy | ROC-AUC | PR-AUC | Violent precision | Violent recall | Confusion (TP/FP/TN/FN) |
|---|---:|---:|---:|---:|---:|---|
| ONNX FP32 | 0.8575 | 0.93695 | 0.94635 | 0.9673 | 0.7400 | 148 / 5 / 195 / 52 |
| Dynamic int8 | 0.8550 | 0.93783 | 0.94671 | 0.9551 | 0.7450 | 149 / 7 / 193 / 51 |
| Static QDQ int8 per-channel | 0.8575 | 0.93554 | 0.93267 | 0.9673 | 0.7400 | 148 / 5 / 195 / 52 |

## FP32 점수 보존 및 임시 기준

| 후보 | Pearson | MAE | P95 |Δ| | Max |Δ| | 0.5 뒤집힘 |
|---|---:|---:|---:|---:|---:|
| Dynamic int8 | 0.99925 | 0.00700 | 0.03514 | 0.14873 | 5/400 (1.25%) |
| Static QDQ int8 | 0.99962 | 0.00505 | 0.02754 | 0.09684 | 0/400 (0%) |

현재 `config.json`의 제안 기준(Pearson ≥0.99, MAE ≤0.03, 뒤집힘 ≤1%)에는 static QDQ가 모두 들어오고 dynamic int8은 뒤집힘 비율을 넘는다. 기존 W3 브리프는 MAE ≤0.02를 제안해 config 값과 다르지만, 두 후보의 MAE 결과는 이 두 제안값 아래다. 기준은 사용자 확정 전이므로 최종 도입 `pass`가 아니라 **정확도 근거 추가, 기준 확정 대기**로 기록한다.

현재 0.5에서 FP32 및 static QDQ의 violent recall은 74%다. 과거 RWF 계획의 recall 90% 목표는 제안값이며 아직 운영 목표로 확정되지 않았다. 이번 held-out 자료로 threshold를 조정하지 않았고, 결과를 본 뒤 이 400개를 재사용해 threshold를 선택하면 독립 평가가 아니게 된다.

## 적용 범위와 남은 한계

- RWF의 violent/non-violent 라벨은 R(2+1)D violence 점수 평가에 맞는다. CLIP 컷 위치 라벨이나 YAMNet의 E4 음향 클래스 라벨은 제공하지 않으므로 두 후보는 별도 task-specific 라벨 없이는 hold다.
- 159개 grouped validation은 official train 1,600개 안의 split이다. 현재 ONNX 후보의 원 checkpoint는 기존 random split에서 학습된 모델이므로 grouped validation에 누수가 없다고 볼 수 없다. 이를 독립 평가라고 부르지 않는다.
- official held-out 400은 이번 frozen-candidate 비교에 한 번 사용했다. 후속 모델·threshold 변경 결과를 같은 400에서 다시 비교하면 선택 편향 위험이 생긴다. 새 독립 test 자료가 없으면 이를 최종 confirmation set으로 다시 주장하지 않는다.
- RWF 평가는 품질만 다룬다. Linux x86 runtime/메모리 이득은 측정하지 않았고, Fusion 호출 경로도 바꾸지 않았다.
