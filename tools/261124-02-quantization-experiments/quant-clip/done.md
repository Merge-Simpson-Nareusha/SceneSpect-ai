# W4 done (B2.1)

> CLIP FP32 기준은 후속 3회 모두 14 cuts로 재현됐지만 기존 12-cut 기준과의 차이는 미해결이다. 전체 맥락은 [통합·연혁 보고서](../../../docs/reports/261128-01-quantization-integration-and-experiment-history.md)를 참조한다.

## 한 일
- 장면 분할 경로 사실 정리: `quant-clip/NOTES.md`. venv `runs/quantization/envs/W4/`(torch 2.7.1, transformers 4.57.1, onnx 1.17.0, onnxruntime 1.20.1, opencv-headless 4.10.0.84, numpy 1.26.4; `requirements.txt`). 가중치 다운로드 없음(로컬 HF 캐시, HF_HUB_OFFLINE=1). torch 2.5.1은 캐시의 `.bin`을 못 읽어(CVE 제한) 2.7.1로 올림(자기 venv 내).
- 변환(`convert.py`): ONNX fp32(335.3 MiB) -> 동적 int8 후보 3개(`runs/quantization/clip/`, 크기·sha256은 `models.json`). c1 `dyn-int8-matmul` 91.3 MiB, c2 `dyn-int8-matmul-pc`(per-channel) 91.7 MiB, c3 `dyn-int8-pc-skip-tail`(투영+마지막 두 층 MLP FP32 유지) 119.8 MiB. 첫 c3 시도(MatMul+Gemm)는 모델에 Gemm이 없어 c2와 바이트 동일해 폐기(파일 `clip_dyn-int8-matmul-gemm-pc.onnx`는 남아 있음, 미사용). 정적 보정 미사용.
- 정확도(`accuracy.py`, 같은 arm64·스레드 2): `docs/reports/261124-11-quantization-experiments/accuracy/clip/B2.1-<변형>-<입력>-run<N>.json`. fight-30s는 c3를 따로 돌려 fp32 자기대조가 run1·run2로 중복(동일 값).

## 핵심 수치 (JSON 인용, c1/c2/c3)
- 임베딩 코사인 평균: fight 0.9797/0.9840/0.9855, pilot 0.9839/0.9885/0.9907(c3만 >=0.99; 최솟값 pilot c3 0.9741).
- 컷 F1(±0.2s, 대 로컬 FP32 14컷): fight 0.875/0.857/0.857, 컷 수 차이 +4(+28.6%)/0/0 (c1은 spurious 4개).
- pilot-5min: 세 후보 모두 컷 0개 유지(spurious 없음). 인접 유사도 상관 0.849/0.875/0.891, MAE 0.0115/0.0117/0.0091.

## 판정(제안값: F1>=0.98, 컷 수 차이<=2%, 코사인 평균>=0.99)
- 세 후보 모두 fight-30s에서 F1 미달(최고 0.875). 컷 수 차이 기준은 c2·c3만 충족. 코사인 평균은 fight에서 전부 미달. **현 후보는 제안 기준 불통과**, 양자화 노이즈가 0.88 임계 부근 인접 쌍을 뒤집는 것이 원인으로 추정(검증은 임계값 근처 쌍 분석 미실시).

## 이상·주의
- 로컬 arm64 FP32가 fight-30s에서 15숏(컷 14)을 내 기준 보고서 13숏(컷 12)과 다름(F1 0.923). 플랫폼(amd64 Docker 대 arm64)·디코딩 차이 가능, 원인 미조사. 비교는 같은 환경 FP32 기준.
- 부트스트랩은 프레임 단위 코사인 평균·인접 MAE만(컷 F1 CI 없음, 컷 수가 적음). 시간 수치는 쓰지 않음.

## 조정자에게 요청
- 큐 `…/queue/B2.2-dyn-int8-matmul-pc.json`, `B2.2-dyn-int8-pc-skip-tail.json` 작성(정확도 미통과이므로 측정 진행 여부는 결정 필요).
- 필요하면 후속(정적 보정, 레이어 제외 확대, 1차 후보 임계 재검토)은 별도 지시 요청.

## 사용자 확인 필요
- 기준 미달 시 CLIP int8을 접을지, 임계값 재조정/정적 양자화를 더 볼지.
