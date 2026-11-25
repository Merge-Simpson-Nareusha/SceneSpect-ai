# W5 YAMNet 변환·오프라인 정확도 (변환자 + 정확도 감사자) — B3.1

**GOAL:** YAMNet의 양자화 후보 가능성을 확인하고, 가능하면 후보를 만들어 pilot-5min 패치 점수와 E4 5개 클래스(Shout, Yell, Screaming, Slap, Slam) 기준으로 FP32 대비 변화를 판정 가능한 JSON으로 만든다. 속도·메모리 결론은 내지 않는다.

소유 경로: `tools/261124-02-quantization-experiments/quant-yamnet/`, `docs/reports/261124-11-quantization-experiments/accuracy/yamnet/`, `runs/quantization/envs/W5/`, `runs/quantization/yamnet/`.

작업
1. 코드 이해(읽기): `audio_events/yamnet.py`(TF Hub 로드, 16 kHz, 0.96초 패치/0.48초 홉), `fusion/evidence.py` 게이트. 기준선 `docs/reports/261124-02-pilot-5min/result.json`의 `audio_patches`(624)와 `speech`/오디오 추출 경로를 확인.
2. 가중치 확보 확인(**다운로드 금지**): YAMNet 가중치가 로컬에 있는지 찾는다(`merge-simpson_model-cache` 볼륨은 `docker run --rm -v merge-simpson_model-cache:/cache:ro` 로 읽기만, `gpu-bundle/multimodal-fusion/models`, TFHUB 캐시 등). 없으면 여기서 멈추고 필요한 것을 보고한다(`needs-user`).
3. 있으면 venv `runs/quantization/envs/W5/`에 변환에 필요한 패키지(tensorflow-cpu 또는 기존 이미지의 TF 사용 방식, tf2onnx, onnxruntime)를 고정 설치(`quant-yamnet/requirements.txt` 기록). 설치 용량이 매우 크거나(수 GB) 충돌하면 멈추고 보고.
4. FP32 재현: pilot-5min 오디오(16 kHz 모노, 영상에서 ffmpeg로 추출한 wav를 `runs/quantization/yamnet/`에 둠)에서 FP32 패치 점수 계산 → 기준선 `audio_patches` 624와 대조.
5. 후보: ONNX 변환 → onnxruntime 동적 int8(그리고 가능하면 TFLite int8 한 가지). 후보당 최대 3회.
6. 정확도: 패치별 top-k(5) 일치율, E4 5개 클래스 score |Δ| 평균·최대, 게이트 판정 변화(임계 0.3 기준 `audio_supported` 뒤집힘 수), 부트스트랩 95%(seed 42). 59클립 평가셋(`data/korean-eval` 등, 이미 로컬에 있는 경우만)은 보조로만 사용하고 test로 임계값을 정하지 않는다. 스키마(`module: audio_events`, `env: local-arm64`)로 저장·검증(`harness/validate_result.py`).
7. 판정안: 제안값 "E4 5개 클래스 score |Δ| 평균 ≤ 0.02, 게이트 뒤집힘 ≤ 1%"(제안값 표기).

**CPU 규칙:** 측정 락(`runs/quantization/measure.lock`)이 존재하면 CPU를 쓰는 단계(추론·변환)를 하지 말고 대기(2분 간격 확인, 최대 20분). 항상 `OMP_NUM_THREADS=1`. 시간 수치 금지.

완료: `quant-yamnet/done.md`(한 일, 산출물, 핵심 수치 3개, 실패·이상, 요청, 사용자 확인 필요), 응답 15줄 이내. 변환본 측정 요청은 `done.md`에 적는다(`queue/`는 조정자 소유).
