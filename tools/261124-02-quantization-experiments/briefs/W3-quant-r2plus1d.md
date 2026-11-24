# W3 R(2+1)D-18 변환·오프라인 정확도 (페르소나: 변환자 + 정확도 감사자) — B1.1

**GOAL:** R(2+1)D-18(`best_randomsplit.pt`)의 int8 후보를 만들고, pilot-5min에서 FP32 대비 subclip 점수 변화량을 허용 기준으로 판정할 수 있는 정확도 JSON을 만든다. 속도·메모리 결론은 내지 않는다.

소유 경로: `tools/261124-02-quantization-experiments/quant-r2plus1d/`, `docs/reports/261124-11-quantization-experiments/accuracy/r2plus1d/`, `runs/quantization/envs/W3/`, `runs/quantization/r2plus1d/`.

작업
1. 코드 이해(읽기): `fusion/visual.py`(체크포인트 로딩·전처리·윈도 슬라이딩: clip_len 16, stride 10프레임, `train_stride_sec` 0.3311), `r2plus1d_eval.py`. 체크포인트 경로·해시를 기록.
2. venv `runs/quantization/envs/W3/` 생성, `onnx`, `onnxruntime`(필요 시 `openvino`, `nncf`) 고정 버전 설치, 목록을 `tools/…/env/requirements-W3.txt`가 아닌 **자기 폴더** `quant-r2plus1d/requirements.txt`에 기록(`env/`는 W1 소유).
3. FP32 로컬 재현: pilot-5min에서 `fusion/visual.py` 경로를 **호출만 하는 래퍼**로 subclip 점수를 계산해 기준선 `261124-02-pilot-5min/result.json`의 `windows[0].subclip_scores`와 비교(플랫폼 차이 감안한 일치 정도를 기록). 일치가 나쁘면(예: 상관 < 0.99) 멈추고 원인 가설과 함께 보고.
4. 변환 후보를 우선순위대로: (a) ONNX 내보내기 후 onnxruntime 동적/정적 int8(QDQ). 정적 보정은 `calib-list.txt`(RWF-2000 train 200개)만, 같은 전처리 사용. Conv3d 지원 문제 시 (b) 가능한 대안(PyTorch FX 정적 PTQ, OpenVINO NNCF)을 한 개 더 시도. 후보당 최대 3회 시도. 결과 모델은 `runs/quantization/r2plus1d/`에 저장하고 크기·sha256 기록.
5. 정확도(Bx.1): pilot-5min 약 900개 subclip 점수로 FP32 대비 Pearson 상관, MAE, p95 |Δ|, 최대 |Δ|, 임계 0.5 뒤집힘 수, 부트스트랩 95% 구간(seed 42). 후보별 JSON을 스키마(`module: video_score`, `env: local-arm64`)로 저장·검증(`harness/validate_result.py`가 있으면 사용, 없으면 필수 키 수동 확인).
6. 판정안(통과/탈락/미결): 허용 기준은 사용자 확정 전이므로 `제안값`(AUC·recall은 이 영상에 레이블이 없어 미적용)으로 "상관 ≥ 0.99 *그리고* 0.5 뒤집힘 ≤ 1% *그리고* MAE ≤ 0.02"를 쓰고 제안값임을 명시.

완료 기준: 변환본 ≥1개(또는 후보 3회 실패의 원인 기록), 정확도 JSON, `done.md`. 측정 요청이 필요하면 `…/queue/B1.2-<후보>.json`에 모델 경로·입력·실험 ID를 남긴다.
