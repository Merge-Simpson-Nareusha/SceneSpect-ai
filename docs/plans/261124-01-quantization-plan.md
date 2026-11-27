# Fusion 모델 양자화 계획서

> **현재 상태 (2026-11-28):** 이 문서는 착수 시점 계획 원본이다. 실제 결과와 결합 설계는 [양자화 결합 설계·연혁 보고서](../reports/261128-01-quantization-integration-and-experiment-history.md), 현재 상태는 [Goal 분할](261127-01-quantization-goal-breakdown.md)과 [대시보드](../reports/261124-11-quantization-experiments/dashboard.html)를 참조한다. Fusion에는 양자화 모델이 아직 연결되지 않았다.

- 작성일: 2026-11-24
- 상태: **계획만 작성.** 코드 변경·설치·다운로드·실행은 하지 않았다. 아래 수치는 저장소 문서에서 인용했고, 직접 재측정하지 않았다.
- 목적: Fusion CPU 추론 병목(5분 구간 357초, 실시간 1.19배)을 정확도 손실 허용 범위 안에서 줄일 수 있는지 판단한다.

## 0. 근거와 현재 상태

| 항목 | 내용 | 출처 |
|---|---|---|
| FP32 모델 | R(2+1)D-18 `best_randomsplit.pt`(`fusion/visual.py:9` `torch.load`), CLIP ViT-B/32(`shot_split/api.py:18` `CLIPModel.from_pretrained`)+HSV 숏 분할, YAMNet(`audio_events/yamnet.py:25` `hub.load`, TensorFlow) | 코드 확인 |
| 이미 양자화됨 | Whisper medium은 faster-whisper int8(`speech/whisper_transcriber.py`) | 요청 메시지, 코드 파일 존재만 확인 |
| 범위 밖 | YOLO26s/m-pose (Fusion 밖) | 요청 메시지 |
| 기준 속도 | 5분 구간 357초, 30초 영상 약 200초(CPU 4 한도), peak 메모리 약 4.4 GiB | 요청 메시지(미재확인) |
| CPU 한도 영향 | 16.65초 영상 기준 1/2/4/8 CPU = 383.0/200.5/121.4/94.9초 | `docs/reports/261118-02-fusion-cpu-allocation.md` |
| 단일 모델 탐침(M5) | R(2+1)D forward 0.2–0.26초/16프레임 윈도, RSS 1,063 MiB; CLIP+HSV 23프레임 2.4초, RSS 847 MiB | `docs/reports/261117-03-cpu-model-benchmark.md` |
| 전체 FP32 기준선 | 60분 영상(tas-sporting-42.mp4) 측정이 별도 세션에서 진행 중. 결과는 `docs/reports/261124-03-cpu-1gb-full/`. **이 계획은 그 폴더를 읽기만 하고 수정하지 않는다.** | 요청 메시지 |

중요한 제약: 단계별 시간(비디오 R(2+1)D / CLIP / Whisper / YAMNet 비중)이 아직 분해돼 있지 않다. **양자화 우선순위는 이 분해 결과로 최종 확정한다**(§5 1단계). 아래 우선순위는 현 시점의 가설이다.

## 1. 모델별 후보와 우선순위

| 순위 | 모델 | 후보 | 선택 이유 / 가설 | 주요 리스크 |
|---|---|---|---|---|
| 1 | R(2+1)D-18 | (a) PyTorch 동적/정적 PTQ int8(fbgemm), (b) ONNX Runtime int8(QDQ), (c) OpenVINO FP32→INT8(NNCF PTQ) | 3D 합성곱이 5분 구간 시간의 큰 부분일 것으로 추정(미확인). int8 합성곱은 x86 VNNI/AVX2 CPU에서 이득이 가장 크다 | `Conv3d` 양자화 지원이 PyTorch eager에서 제한적 → ONNX/OpenVINO 경로가 현실적. BatchNorm 융합 필요. 정확도 민감 |
| 2 | CLIP ViT-B/32 (이미지 인코더) | (a) ONNX Runtime 동적 int8(Linear/MatMul 위주), (b) 이후 FP16은 CPU에서 이득 없어 제외 | 트랜스포머는 Linear 중심이라 동적 양자화가 안정적. 숏 분할은 임베딩 코사인 거리 임계값 기반이라 작은 임베딩 오차에 비교적 둔감할 것으로 가정(검증 필요) | 임계값 근처 컷이 뒤집힐 수 있음 → 숏 경계 일치율로 평가 |
| 3 | YAMNet | 현행 TF 유지(기준), 후보는 ONNX 변환본 + onnxruntime(이미 `261106-01-yamnet-decision-options.md`에 B안으로 존재) 또는 TFLite int8 | 모델 17 MB로 작아 절대 시간 이득이 작을 가능성이 크다. TF 의존 제거가 더 큰 가치(이미지·메모리) | 변환본 출처·라이선스 확인 필요, 512 클래스 점수 분포 변화가 증거 게이트(`evidence.py` 필터)에 영향 |
| – | Whisper medium | 변경 없음(이미 int8) | 이미 적용됨 | – |
| 제외 | FP16/bfloat16 | CPU 추론에서 AVX512-BF16/AMX 없는 서버면 오히려 느리거나 이득 없음 | 대상 CPU 미확인(§4) | CPU 플래그 확인 뒤에만 재검토 |

단계적 전략: **지연 시간 이득이 큰 순서(가설: R(2+1)D → CLIP → YAMNet)로, 한 번에 한 모델씩 바꾸고** 각각 독립 비교한다. 동시에 바꾸면 정확도 하락의 원인을 분리할 수 없다.

## 2. 정확도 비교 방법

공통 원칙
- 비교 대상은 항상 **같은 입력에 대한 FP32 출력 vs 양자화 출력**이다. 레이블 대비 지표와 FP32 대비 일치도를 둘 다 낸다.
- **test(공식 held-out 400개)로 threshold·보정·설정 선택 금지(#16).** 보정(calibration)용 샘플은 train에서만 뽑는다(수백 클립 이하, 시드 고정, 목록 저장).
- 양자화 설정(방식, 보정 샘플, 제외 연산자)은 validation 결과로 정한 뒤 동결하고, test는 **동결 후 한 번만** 평가해 보고한다. test는 최종 판정 단계(§5 6단계)에서만 연다.
- FP32 임계값(예: R(2+1)D 판정 threshold, YAMNet 클래스·score 하한)은 **그대로 유지**하고 양자화 모델에 재튜닝하지 않는다. 재튜닝이 필요하다면 그 자체를 정확도 하락으로 기록한다.
- 주의: `best_randomsplit.pt`는 이전 random split(누수 가능)으로 학습됐다(`261027-02-RWF2000-GROUPED-VALIDATION-PLAN.md`). 따라서 RWF-2000 validation 점수는 **절대 성능이 아니라 FP32 대비 상대 변화**를 보는 용도로만 쓴다. grouped split 후보 manifest(train 1,441 / validation 159)와 기존 validation 160개 중 어느 쪽을 쓸지는 열린 질문 Q3.

| 모델 | 데이터셋 | 지표 | 허용 하락 기준(제안, 사용자 확정 필요) |
|---|---|---|---|
| R(2+1)D | RWF-2000 validation(grouped manifest 후보), 보정은 train 일부 | AUC, 고정 threshold에서 F1/recall(폭력), FP32 대비 예측 일치율, 점수 |Δ| 분포(평균·p95·최대) | AUC 하락 ≤ 0.01 *그리고* 폭력 recall 하락 ≤ 1%p, 예측 일치율 ≥ 98%(제안) |
| CLIP+HSV 숏 분할 | `docs/reports/261027-05-shot-split-report` 등 기존 숏 분할 비교 영상 + 60분 영상 | FP32 대비 컷 위치 일치율(±0.2초 허용, 샘플 간격 0.2초 기준), 컷 수 차이, 임베딩 코사인 유사도 | 컷 일치율(F1) ≥ 0.98, 컷 수 차이 ≤ 2%(제안) |
| YAMNet | 59개 클립 평가셋(`261110-03-yamnet-59clip-rerun-report.md`) | FP32 대비 top-k 클래스 일치율, E4 5개 클래스(Shout, Yell, Screaming, Slap, Slam) score |Δ|, 평가셋의 게이트 통과 여부 변화 | 게이트 판정(`audio_supported`/`audio_only_unverified`) 불일치 클립 ≤ 1개(59개 중), 5개 클래스 score |Δ| 평균 ≤ 0.02(제안) |
| 통합(Fusion) | 같은 60분 영상 + 5분 구간 + 기존 스모크 영상 | 최종 이벤트 목록(시작·끝 ms, 상태)의 FP32 대비 일치율, `fusion-result.schema.json` 유효성 | 이벤트 일치율 ≥ 95%, 스키마 위반 0(제안) |

소규모 평가셋(59개, validation 약 160개)이므로 하락 판정은 **점추정 + 부트스트랩 95% 구간**을 함께 적고, 구간이 허용선을 걸치면 "미결"로 표기한다.

## 3. 속도·메모리 측정 방법

- 기준선: FP32 전체 Fusion 측정(`261124-03-cpu-1gb-full/`, 60분 영상) **완료 후** 그 입력·설정을 그대로 사용. 기준선이 없으면 5분 구간(`261124-02-pilot-5min`)으로 대체하되 보고서에 명시한다.
- 동일 조건 고정: 같은 영상, 같은 Docker 이미지 베이스, 같은 CPU 한도(우선 4 CPU 한도 + 기준선이 쓴 1GB 조건 확인; 기준선 문서에서 정확한 값을 읽어 복사), OMP/MKL/OpenBLAS/TF 스레드 환경변수 동일(`261118-02` 방식 재사용).
- 단계별 분해: 모델 로드(cold), 첫 추론(warm-up), 정상 구간 처리량, 단계별 시간(디코딩/숏 분할/R(2+1)D/Whisper/YAMNet), 전체 경과 시간.
- 반복: 조건별 최소 3회 실행, 중앙값과 범위 보고(기존 보고서의 "1회" 한계 보완). cold/warm 분리, 모델 캐시 상태 기록.
- 메모리: 컨테이너 cgroup peak(`memory.peak`) + 프로세스 RSS. FP32 4.4 GiB 대비 비교. 모델 파일 크기와 sha256 기록.
- 양자화 모델 변환·보정 시간은 별도 항목(배포 부담)이며 추론 시간에 합산하지 않는다.
- 판정 기준(제안): 전체 처리 시간이 FP32 대비 **≥ 25% 단축** 또는 peak 메모리 **≥ 25% 감소**여야 도입 가치가 있다고 본다. 미달이면 정확도가 같아도 도입하지 않는다(복잡도 대비 이득 없음).

## 4. 대상 환경별 리스크

| 환경 | 리스크 |
|---|---|
| 로컬 amd64 Docker(M5 호스트에서 에뮬레이션) | `linux/amd64`가 Rosetta/QEMU 위에서 돌면 **AVX2/VNNI 경로와 int8 성능이 실제 서버와 크게 다르다.** 에뮬레이션에서 int8이 FP32보다 느리거나 빨라 보여도 서버 결론으로 쓰면 안 된다. 기존 보고서도 같은 한계를 명시함. 정확도 비교는 환경 무관하게 유효하지만(비트 단위 동일은 아님), **속도 결론은 불가** |
| 실제 Linux x86_64 CPU 서버 | 서버 CPU 사양이 미확인(Q1). VNNI/AVX512 유무에 따라 int8 이득이 0~2배 이상으로 갈림. ONNX Runtime/OpenVINO의 실행 provider·스레드 설정이 결과에 영향. 저장소의 캠퍼스 서버 메모 기준 GPU 서버는 CPU 추론 후보 환경과 다를 수 있음 |
| Apple Silicon arm64 직접 실행 | fbgemm(x86 전용)은 쓸 수 없고 qnnpack 경로로 달라진다. 서버 결론과 무관 |
| 공통 | 양자화 모델 파일을 별도 배포물로 관리해야 함(해시·버전·변환 스크립트 재현성). 의존성(onnxruntime/openvino) 추가는 이미지 크기·`requirements-fusion-api.txt` 영향. 변환본과 FP32의 라이선스 확인 필요 |

속도 측정은 **실제 Linux x86_64 CPU 서버에서 한 번은 반드시** 수행하는 것을 도입 조건으로 한다. 서버가 없으면 결론을 "정확도 동등성만 확인, 속도는 미검증"으로 남긴다.

## 5. 단계별 작업 순서와 산출물

날짜-번호 규칙은 `MMNN-`(예: `261124-NN-`)을 따른다. 아래 번호는 예시이며 작업 시점의 마지막 번호 다음 값을 쓴다.

| 단계 | 작업 | 산출물 경로 | 완료 기준 |
|---|---|---|---|
| 0 | 결정 로그 작성(워크스페이스 규칙상 문서 작업 전 필수) | `_wiki/decisions/2026-11-24-fusion-quantization-plan.md` (+ Merge-simpson 허브 링크는 사용자 요청 시) | 이 계획의 결정·가정·열린 질문 요약. *이번 세션에서는 작성하지 않음(§7 참고)* |
| 1 | 기준선 단계 분해: FP32 결과(`261124-03-cpu-1gb-full/`)에서 단계별 시간·메모리를 읽어 우선순위 확정 | `docs/reports/261124-NN-quantization-baseline-breakdown.md` | 모델별 시간 비중 표. 이득 큰 순서로 §1 순위 확정/수정 |
| 2 | 대상 서버 CPU 확인(Q1)·평가 manifest 확정(Q3)·허용 하락 기준 사용자 확정(Q2) | 위 보고서에 포함 | 사용자 승인 |
| 3 | 양자화 모델 1개 변환·보정(train 샘플, 시드 고정) | `tools/261124-NN-quantize-<model>.py`(일회성 스크립트), 변환본은 `runs/`(로컬 전용), 해시 기록 | 변환 재현 가능, 해시·보정 목록 저장 |
| 4 | validation 정확도 비교(§2) | `docs/reports/261124-NN-quantization-accuracy-<model>.md` | FP32 대비 표 + 부트스트랩 구간 |
| 5 | 속도·메모리 측정(§3), 로컬 amd64 + 실제 Linux 서버 | `docs/reports/261124-NN-quantization-speed-<model>.md` | 반복 실행 중앙값, 환경 구분 표기 |
| 6 | 설정 동결 후 test 1회 평가, Fusion 통합 비교 | `docs/reports/261124-NN-quantization-final.md` | 도입/보류/기각 판정과 근거 |
| 7 | (도입 시) 코드 반영·테스트·이미지 영향 | `fusion/`·`requirements-*.txt`, `tests/`, 결정 기록 갱신 | 기존 테스트 통과, 스키마 불변 |

모델 1→2→3 순서로 3~5단계를 반복하고, 한 모델이 정확도 기준을 못 넘으면 그 모델은 FP32 유지로 기각하고 다음으로 넘어간다.

## 6. 미확인 사항·열린 질문

- Q1. 실제 배포 Linux CPU 서버의 CPU 모델·코어 수·AVX2/AVX512/VNNI/AMX 지원은? (현재 문서에 없음)
- Q2. 허용 하락 기준(§2 표의 수치)은 제안값이다. 사용자 확정이 필요하다.
- Q3. 평가 기준 split: 기존 validation 160개 vs grouped 후보 manifest(159개). `best_randomsplit.pt`가 random split 학습이라 어느 쪽도 완전한 held-out이 아니다.
- Q4. 단계별 시간 비중 미확인. R(2+1)D가 정말 지배적인지는 기준선 분해 후에 안다. 요청 메시지의 4.4 GiB peak도 어느 단계에서 발생했는지 모른다.
- Q5. R(2+1)D `Conv3d`의 ONNX int8 / OpenVINO INT8 변환이 현재 체크포인트·opset에서 깨끗이 되는지는 시도 전까지 미확인.
- Q6. YAMNet ONNX 변환본의 출처·라이선스(기존 결정 문서 B안의 선결 조건).
- Q7. 1GB 메모리 한도(폴더명 `cpu-1gb`)가 컨테이너 한도인지 데이터 규모인지 확인 필요. 4.4 GiB peak와 상충하면 양자화만으로 해결되지 않을 수 있음.
- Q8. 60분 영상 하나는 대표성이 낮다. 정확도 판정에는 다른 영상 유형(일상/싸움 영상: `261118-04-experiment-*`)을 추가할지.
- Q9. 시스템 메모의 캠퍼스 GPU 서버 제약(VRAM 절반 이하)은 CPU 양자화와 무관하지만, GPU 경로를 양자화 대상에 넣을지(FP16)는 이 계획 범위 밖으로 두었다.

## 7. 이번 작업의 범위 메모

요청 세션이 저장 파일을 이 문서 한 개로 한정했으므로, 워크스페이스 규칙의 `_wiki/decisions/` 결정 로그와 Merge-simpson 허브 갱신은 **작성하지 않았다.** 단계 0에서 사용자 승인 뒤 만든다.
