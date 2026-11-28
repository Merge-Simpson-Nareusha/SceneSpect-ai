# 실험 출처·환경 미상 항목 재확인 계획

- 작성일: 2026-11-29
- 요청: 실험 JSON·대시보드에서 환경이 `unknown`이거나 설명되지 않은 지표를 찾아 근거로 보강하고, 재현 가능한 실행으로 새 결과를 남긴다.
- 실행 도구: 기존 `harness/run_pipeline.py`, `tools/261128-02-quantization-labeled-video/evaluate_r2plus1d.py`를 재사용한다.

## 조사 결과와 처리 원칙

139개 실험 JSON에서 문자열 `unknown`이 실제로 들어간 결과는 과거 A0 기준선 import 1건이다. 원본 `summary.json`에는 점수·CPU 한도·호스트 코어 수가 있지만 당시 Git SHA, Docker 이미지 ID, 라이브러리·스레드 지문, host load, timestamp가 기록되지 않았다. 해당 시점 정보를 사후 추정해 채우지 않는다. 새 측정 A0c를 완전한 지문으로 만들고, 기존 가져오기 행은 `not_recorded_in_source`로 명확히 표시한다.

| 항목 | 현재 증거 | 조치 |
|---|---|---|
| A0 historical baseline | 실행값은 있으나 실행 환경 지문이 원본에 없음 | A0c 전체 FP32 pipeline 3회 재측정; 과거 행은 원본 미기록으로 보존 |
| scene_split residual | 오프라인 허브 대기 수정 후에도 A0b 대비 과거 기준선 +33~49%; 기준선 host 환경 미상 | A0c 전체 실행 3회와 같은 조건의 A1c 독립 scene_split 3회를 짝지어 현행 지연·분산 비교 |
| YAMNet stage delta | A1 단독 중앙값 10.9s 대 A0b pipeline 23.1s, 원인 미상 | A0c pipeline과 A1c audio_events 단독 3회씩 같은 지문·스레드로 비교 |
| RWF-2000 label summary | 세 dashboard 요약 행은 `local-arm64`만 있고 전체 지문 없음; 상세 기존 결과는 CPU·Torch·ORT·thread·model hash·data hash 기록 | 동일 공식 val 400개를 고정 threshold로 재평가하고 전체 지문/모델 SHA 저장. 결과를 조정에 사용하지 않음 |
| AIRTLab 175/697 요약 행 | 8개 dashboard JSON에서 `env_fingerprint` 생략; 대응 원시 결과 JSON에는 전체 환경 지문·모델 hash가 있음 | 재추론 없이 원시 JSON의 동일 지문/모델 SHA를 요약 행에 이관 |
| video_score seek 대 sequential | 과거에는 미측정이었으나 A7에서 ARM64 1쌍 결과 54.44s 대 27.10s, 점수 parity exact | 이미 답한 비교라 재실험하지 않고 상태/요약 문구를 갱신; 1쌍이므로 일반 성능 확정값은 아님 |

## 실행 Domain과 순서

### D0 — 기록 지문 대조·요약 정비

- 원시 JSON을 기준으로 파생 accuracy 행에 있는 누락 가능한 출처 정보만 이관한다.
- historical baseline의 미수집 필드는 사실대로 `not_recorded_in_source`로 표시한다. 이 필드가 복구된 것으로 표현하지 않는다.
- RWF-2000 원본은 기존 로컬 파일만 사용한다. 다운로드·재배포하지 않는다.

### D1 — A0c 기준선과 A1c 원인 분리

- 입력: `pilot-5min`, 동일한 `fusion-api:local`, `linux/amd64` image, CPU 4, OMP/MKL/OPENBLAS/TF intra 4, inter 1, offline hub, network none, model/cache read-only.
- 후보: A0c 전체 pipeline FP32 3회; A1c `scene_split` 단독 3회; A1c `audio_events` 단독 3회.
- 1분 load가 6 미만일 때 시작하고 각 run JSON에 지문·시작/진행 load·Docker 상태를 남긴다. 기존 측정 lock을 지킨다.
- 각 실행은 새 컨테이너/새 프로세스라 모델 load는 cold; 영상·체중 파일의 OS page cache는 제거하지 않으며 그 상태를 강제로 cold라고 부르지 않는다.
- 판정: historical A0와의 절대 차이는 환경이 미상인 탓에 확정하지 않는다. A0c와 A1c의 동일 환경 결과로 현재 pipeline 내부·독립 모듈의 차이와 변동폭만 해석한다.

### D2 — RWF-2000 공식 val 정확도 재현

- 기존 로컬 공식 val 400개, 200개/class, 기존 ONNX FP32·dynamic INT8·static QDQ와 같은 모델 hash를 고정한다.
- Torch FP32 / ONNX FP32 / dynamic INT8 / static QDQ를 같은 추론기·전처리·threshold 0.5로 재평가한다. 학습·보정·threshold 선택 금지.
- 이 저장소 `.venv`의 네이티브 ARM64·Torch 2.14.0·ORT 1.32.0 환경을 사용한다. Docker `fusion-api:local`의 ORT 1.23.2는 dynamic INT8의 `ConvInteger` CPU 커널이 없어 초기 평가가 시작 단계에서 중단됐다. 기존 버전은 세 ONNX 세션 생성을 확인했고, 현재 전체 평가를 재실행 중이다.
- 전체 OS/CPU/Python/library/thread, data manifest, file hash, model hash, code HEAD를 결과 JSON에 저장하고 기존 metric과 일치율을 비교한다.
- 이 재현은 과거 지문을 복구하지 않고, 현재 실행을 완전히 기록하는 작업이다.

## 백그라운드 실행 방식

세 종류의 시간 측정(A0c/A1c)은 하나의 백그라운드 batch로 제출하되 측정 lock과 동일 호스트를 공유하므로 실행은 직렬화한다. 동시 실행은 서로 CPU·메모리를 빼앗아 시간을 오염시키므로 사용하지 않는다. RWF accuracy는 시간 결론을 내지 않지만, 같은 모델·디스크를 쓰므로 자원 경합이 없게 같은 batch 끝에 둔다. 평가 런타임 결함을 확인한 뒤에는 이미 완료된 시간 측정을 반복하지 않고 RWF 정확도만 네이티브 ARM64에서 이어 실행한다.

## 완료 조건

- A0c 3/3, A1c scene 3/3, A1c audio 3/3, RWF 400개 평가의 성공/실패 수·고정 조건·hash를 기록.
- 새 결과의 fingerprint에는 `unknown`을 허용하지 않는다. 읽을 수 없는 값은 실행 실패로 표시하고 원인을 기록한다.
- 대시보드 요약에서 historical 미수집 값과 새 재현 결과를 구분하고, 원래 실행 사실을 덮어쓰지 않는다.
- README나 데이터 원본을 외부로 업로드하지 않는다. 원본 영상은 로컬 전용이다.
