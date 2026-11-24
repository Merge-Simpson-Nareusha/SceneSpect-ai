# W4 CLIP ViT-B/32 변환·오프라인 정확도 (페르소나: 변환자 + 정확도 감사자) — B2.1

**GOAL:** CLIP 이미지 인코더의 int8 후보를 만들고, 장면 분할에 쓰이는 임베딩·인접 프레임 유사도·컷 위치가 FP32와 얼마나 같은지 `pilot-5min`(연속값)과 `fight-30s`(컷 일치율)에서 판정 가능한 정확도 JSON으로 만든다. 속도·메모리 결론은 내지 않는다.

소유 경로: `tools/261124-02-quantization-experiments/quant-clip/`, `docs/reports/261124-11-quantization-experiments/accuracy/clip/`, `runs/quantization/envs/W4/`, `runs/quantization/clip/`.

작업
1. 코드 이해(읽기): `shot_split/api.py`(`CLIPModel.from_pretrained`, 프레임 샘플링 0.2초 간격, 컷 판단 방식), `shot_split/detector.py`, `config.py`. 어떤 출력(임베딩 코사인 거리, HSV 결합, 임계값)이 컷을 결정하는지 `quant-clip/NOTES.md`에 사실로 정리.
2. venv `runs/quantization/envs/W4/` 생성, `onnx`, `onnxruntime`(필요 시 `optimum`) 고정 설치, `quant-clip/requirements.txt`에 기록. CLIP 가중치는 **이미 로컬 HF 캐시에 있는 것만** 사용(다운로드 금지; 없으면 멈추고 보고).
3. FP32 로컬 재현: 두 입력에서 기존 장면 분할 경로를 호출만 하는 래퍼로 프레임별 임베딩과 컷 목록을 저장. fight-30s는 기준 `docs/reports/261118-04-experiment-fight/result.json`의 13숏과 대조(일치 정도 기록).
4. 변환: ONNX 내보내기(이미지 인코더) → onnxruntime 동적 int8(Linear/MatMul). 필요 시 정적 보정은 `calib-list.txt` 이미지에서 프레임을 뽑아서만(RWF-2000 train, 평가 입력 사용 금지). 후보당 최대 3회. 변환본·크기·sha256 기록.
5. 정확도(Bx.1): ① 프레임별 임베딩 코사인(FP32 대 int8) 평균·최솟값·p5 ② 인접 프레임 유사도 곡선의 상관·MAE ③ 컷 목록 일치율(±0.2초 허용, F1)과 컷 수 차이 — fight-30s에서 ④ pilot-5min에서 spurious 컷 발생 여부(FP32 숏 1개 유지). 스키마(`module: scene_split`, `env: local-arm64`) JSON 저장, 부트스트랩은 프레임 단위(seed 42).
6. 판정안: 제안값 "컷 F1 ≥ 0.98, 컷 수 차이 ≤ 2%, 임베딩 코사인 평균 ≥ 0.99". 제안값임을 명시.

완료 기준: 변환본 ≥1개(또는 원인 기록), 정확도 JSON, `done.md`. 측정 요청은 `…/queue/B2.2-<후보>.json`에 남긴다.
