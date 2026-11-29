# Fusion 양자화 코드 브랜치 사용 안내

- 작성일: 2026-11-29
- 기준 코드: `experiment/#45-fusion-quantization` @ `1a2eaa1`
- 효율 후보의 선정 근거 및 한계: [배포 버전 설계](../research/261129-03-quantization-deployment-variants-design.md)
- 코드 비교·결과 대시보드: [양자화 배포 대시보드](../reports/261124-11-quantization-experiments/261129-03-quantization-deployment-dashboard.html)

## 두 브랜치

| 브랜치 | 목적 | 영상 모델 코드 | 사용 판단 |
|---|---|---|---|
| `experiment/#45-quantization-no-regression` | 양자화로 새 정확도 회귀가 생기지 않게 기존 결과를 기준으로 삼음 | 기존 Torch FP32를 그대로 사용 | 정확도 감소를 원치 않을 때 기준판. 기존 모델의 절대 정확도까지 보장하는 뜻은 아님 |
| `experiment/#45-quantization-efficiency` | static QDQ 효율 후보를 기존 Fusion 호출 경로에서 선택 가능하게 함 | Torch FP32 기본값 + 선택형 ORT CPU INT8 | 모든 평가 split에서 정확도 무하락을 충족하지 않아 배포 hold |

두 브랜치는 같은 실험 기준 커밋에서 갈라진다. 기준판에는 inference 코드 변경이 없다. 효율판에서만 `fusion/run.py`가 backend/ONNX 경로 인자를 검증하고 `fusion/visual.py`가 ORT 세션으로 logits를 가져오는 경로를 추가한다. 기존 `fusion.worker`는 `--video-backend`를 넘기지 않으므로 default Torch 경로를 계속 호출한다.

## 재현 가능한 호출

FP32 기준판 또는 효율판의 기본 동작:

```bash
python -m fusion.run VIDEO --ckpt best.pt --out out.json
```

효율판의 static QDQ opt-in:

```bash
pip install -r fusion/requirements-onnx-quantized.txt
python -m fusion.run VIDEO \
  --video-backend onnx-static-pc \
  --video-onnx runs/quantization/r2plus1d/r2plus1d18-static-pc.onnx \
  --out out.json
```

이 실행은 영상 모델을 CPU ONNX Runtime으로 고정한다. `--video-onnx` 누락이나 모델/session 오류가 나면 자동으로 Torch로 되돌아가지 않고 명확히 실패한다. Fusion 출력 JSON 필드는 유지한다. quantized ONNX는 git에 포함하지 않고 로컬 `runs/` artifact로 관리하며, 실제 배포 묶음에는 파일 SHA-256·출처 checkpoint SHA-256·ORT 버전을 함께 기록해야 한다.

## 바뀐 것과 고정한 것

- 변경: Torch `build_model`+checkpoint 실행 대신 `r2plus1d18-static-pc.onnx`의 ORT CPU session을 선택할 수 있다. FP32 checkpoint를 ONNX opset 17로 export한 뒤 MinMax static QDQ, QInt8 per-channel weights, QUInt8 activations로 변환한 파일이다.
- 고정: 모델 weight 출처, class order, 16-frame sampler, `preprocess_video`, logits→softmax violent score, subclip max aggregation, video threshold 0.5, YAMNet/Whisper, same-shot audio evidence gate, output JSON 계약.
- 원인 해석: quantization은 weight/activation 수치 표현을 저정밀 정수와 scale/zero-point 기반으로 바꾼다. 반올림 오차가 logits와 threshold 근처 score를 움직여 label 판정을 뒤집을 수 있다. 다른 요소를 고정해 발생 차이를 R(2+1)D의 quantized 연산 표현으로 좁힌다.
- 의미: static QDQ는 일부 평가에서 FP32보다 정확도가 낮으므로 이 코드 변경은 “무하락판”이 아니라 효율 비교 후보다.

## 모델·결과 생성 경로

- checkpoint → ONNX FP32: `tools/261124-02-quantization-experiments/quant-r2plus1d/export_onnx.py` (opset 17)
- calibration 및 static QDQ: `tools/261124-02-quantization-experiments/quant-r2plus1d/quantize.py static-pc`, `tools/261124-02-quantization-experiments/calib-list.txt` (RWF-2000 train 200 clips; 평가 자료 제외)
- official RWF label 평가: `tools/261124-02-quantization-experiments/quant-r2plus1d/evaluate_rwf_official_val.py`
- AIRTLab/VID label 평가: `tools/261128-02-quantization-labeled-video/evaluate_r2plus1d.py`; 결과 요약 [실험 기록](../reports/261128-02-quantization-labeled-video-experiment-record.md)
- 결과 해석: RWF official val에서 FP32와 static accuracy 85.75%, recall 74.0%, score flip 0/400. AIRTLab+VID에서 FP32 74.75% 대비 static 74.61% (−0.14pp), recall 70.44%→69.98%, flip 3/697 (0.43%). VID 단독은 FP32 81.99% 대비 static 81.61%. 측정 split 전체를 놓고 보면 정확도 무하락 조건에 실패한다.

## 다음 작업 경계

실행시간·RSS 성능 측정은 여기서 다시 하지 않았다. 정확도 hold를 포함한 비교 순서·환경 고정·반복 횟수는 [runtime 재측정 계획](../plans/261129-03-quantization-runtime-remeasurement-plan.md)에 있으며, 계획 실행 시 성능 표를 별도 페이지에 작성한다. push·PR·merge는 수행하지 않았다.
