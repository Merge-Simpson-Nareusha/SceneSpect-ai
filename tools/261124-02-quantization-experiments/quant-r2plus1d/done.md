# W3 done — R(2+1)D-18 변환·오프라인 정확도 (B1.1)

> 이후 RWF official val 평가, ARM64 runtime 파일럿, 전체 결합 제안은 [통합·연혁 보고서](../../../docs/reports/261128-01-quantization-integration-and-experiment-history.md)를 참조한다. 임시 gate 통과는 최종 제품 승인이 아니다.

## 한 일
- 체크포인트 `gpu-bundle/multimodal-fusion/models/r2plus1d18/best_randomsplit.pt` sha256 `6893832e...fcdf` (376 MB). `fusion/visual.py`는 호출만(수정 없음).
- venv `runs/quantization/envs/W3/`(torch 2.14.0, onnx 1.23.2, onnxruntime 1.32.0 등, `requirements.txt`). 스레드 2.
- FP32 재현(arm64 vs Docker amd64 기준선): 서브클립 57개, Pearson 0.9983, MAE 0.0150, 최대 |Δ| 0.0711 → 기준(0.99) 통과. 숏 점수 0.9137 vs 0.8956. (`fp32-repro-vs-baseline.json`)
- 변환: ONNX FP32(opset 17) → (a1) 동적 int8, (a2) 정적 QDQ int8(채널 단위, MinMax, `calib-list.txt` 200개). 각 1회 성공, 실패 없음(`attempts.log`). (b) OpenVINO/NNCF는 (a) 성공으로 시도 안 함.
- 정확도: pilot-5min에서 10프레임 간격 슬라이딩 윈도 885개(FP32 기준).

## 산출물
- 모델(로컬 전용): `runs/quantization/r2plus1d/r2plus1d18-{fp32,dynamic,static-pc}.onnx` (크기·sha256은 각 JSON·`attempts.log`)
- 정확도 JSON: `docs/reports/261124-11-quantization-experiments/accuracy/r2plus1d/B1.1-{onnx-fp32,onnx-int8-dynamic,onnx-int8-static-qdq-pc}-run1.json`, `subclip_scores.npz`
- 스크립트: `common.py repro_fp32.py export_onnx.py quantize.py evaluate.py`

## 핵심 수치 (FP32 대비, n=885)
| 후보 | Pearson | MAE | p95 abs Δ | 최대 abs Δ | 0.5 뒤집힘 | 제안값 판정 |
|---|---|---|---|---|---|---|
| 정적 QDQ int8 (채널) | 0.9990 [0.9988, 0.9992] | 0.0071 [0.0065, 0.0077] | 0.0263 | 0.0722 | 7 (0.79%) | 통과 |
| 동적 int8 | 0.9968 | 0.0246 | 0.0841 | 0.1672 | 25 (2.82%) | 탈락(MAE, 뒤집힘) |
| ONNX FP32 (내보내기 검증) | 1.0000 | 0.0000 | 0 | 0 | 0 | 변환 무결 |
(구간=부트스트랩 95%, seed 42. 공식 57 서브클립만 보면 정적 상관 0.9984, MAE 0.0094, 뒤집힘 1.)

## 이상·주의
- 브리프의 "약 900개 subclip"과 달리 공식 경로(`sample_windows`)는 57개뿐이라, 윈도가 겹치는 10프레임 슬라이딩 885개를 주 평가로 썼다(57개 결과도 JSON `official_57`에 포함). 윈도가 겹쳐 부트스트랩 구간은 낙관적.
- 플랫폼 노이즈(arm64 vs amd64 FP32 MAE 0.015)가 MAE 기준 0.02에 근접 — MAE 기준은 같은 환경 비교로만 해석.
- 판정은 제안값(상관≥0.99 그리고 뒤집힘≤1% 그리고 MAE≤0.02), 사용자 확정 전. 정적 뒤집힘 0.79%는 1% 한계에 가까움. 레이블 없어 AUC/recall 미적용.
- 시간 수치는 측정·결론하지 않음. `harness/validate_result.py`로 JSON 3개 모두 PASS.

## 조정자에게 요청
- 속도 측정 요청 `queue/B1.2-onnx-int8-static-qdq-pc.json` 작성 권한은 조정자 소유 경로라 아래 내용을 대신 등록 요청: 모델 `runs/quantization/r2plus1d/r2plus1d18-static-pc.onnx`, 입력 pilot-5min, 실험 ID B1.2. (동적은 정확도 탈락이라 비권장.) 주의: fusion 코드는 torch 경로이므로 ONNX 추론 래퍼 필요 — W1 하네스 확인 필요.
## 사용자 확인 필요
- 허용 기준 확정(제안값 그대로 쓸지).
