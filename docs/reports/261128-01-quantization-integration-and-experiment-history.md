# Fusion 양자화 결합 설계와 실험 연혁

- 작성일: 2026-11-28
- 목적: 현재 Fusion 구현, 각 양자화 실험의 동기·조건·결과, 통과 후 결합될 구조를 한 곳에서 연결한다.
- 대시보드: [양자화 결과 대시보드](261124-11-quantization-experiments/dashboard.html)
- 기준 상태: 실험/연구용 ONNX 파일은 Fusion 호출 경로에 연결되지 않았다. 본 문서의 결합 구조는 검증 후 적용할 설계다.
- 상위 상태: [실험 Goal과 잔여 gate](../plans/261127-01-quantization-goal-breakdown.md), [실험 status](../../tools/261124-02-quantization-experiments/status.md)

## 먼저 보는 결론

전체 양자화 결과는 “세 모델의 모든 코드를 합친 하나의 모델”이 아니다. Fusion이 이미 제공하는 멀티모달 파이프라인은 유지하고, 품질 및 실제 Linux x86 성능 gate를 통과한 모델에 한해서 각 추론 호출부를 ONNX Runtime backend로 하나씩 교체한 조합이다. 각 후보는 FP32로 즉시 되돌릴 수 있도록 명시적 설정 또는 feature flag로 선택한다. 현재 세 후보 중 제품 적용이 승인된 것은 없다.

대시보드의 Mermaid 그림은 두 층을 구분한다. **현재**는 Fusion의 Torch/Transformers/TensorFlow 경로이고, **제안**은 공통 데이터 흐름과 이벤트 조립을 유지하면서 검증을 통과한 모델 실행부만 ORT로 바꾸는 경로다. 점선 경로는 실험 harness이며 현 제품 경로가 아니다.

## 현재 Fusion 코드와 달라질 점

| 영역 | 현재 Fusion | 제안 결합 후 | 바뀌는 범위 |
|---|---|---|---|
| 장면 분할 | `shot_split/api.py`에서 Transformers `CLIPModel`/`CLIPProcessor` 로드, CLIP+HSV 후보 병합·정밀화 | CLIP ONNX/ORT backend가 같은 프레임 입력에서 임베딩을 출력. 이후 cosine/HSV, merge/refine는 기존 코드 유지 | `detect()`의 모델 로드·임베딩 호출 경계 |
| 폭력 점수 | `fusion/visual.py`가 Torch checkpoint를 로드하고 16-frame clip을 preprocess한 뒤 softmax 및 subclip max 계산 | ORT가 같은 tensor 입력으로 2-class logits를 반환. softmax, violent class 선택, subclip max, shot score 계약 유지 | `load_model`/forward 호출 경계 |
| 음향 이벤트 | `audio_events/yamnet.py`가 TF Hub SavedModel로 16 kHz mono 오디오를 추론하고 5개 target class를 반환 | YAMNet ONNX/ORT가 기존과 같은 패치·클래스·시간 출력 계약을 반환 | `_load()`/score 추론 경계 |
| 파이프라인 제어 | `fusion/run.py`가 장면·오디오·영상·Whisper 실행을 조정하고 `build_events`와 JSON 저장 | 동일. 모델 backend 설정만 전달하고 오류·누락·fallback을 기존 출력 스키마로 기록 | CLI/config에 backend 선택 및 모델 manifest 연결 |
| 결과 계약 | `windows`, `audio_patches`, `events`, `suppressed_events`, `settings`, `performance` 등 | 필드·단위·타임스탬프 불변. 동일 입력의 FP32/ORT 결과를 schema 및 이벤트 diff로 검증 | 결과 schema는 변경하지 않음 |

여기서 최소 변경 경계는 “모델 adapter + 설정/manifest”다. 장면 분할 규칙이나 `fusion/evidence.py`의 visual/audio gate를 양자화와 함께 바꾸면 결과 변화의 원인을 분리할 수 없으므로 별도 실험으로 다룬다. 모델 파일은 현재 로컬 `runs/quantization/`에 있어 배포 경로·sha256·변환 재현 절차를 고정하기 전에는 제품 설정에서 선택할 수 없다.

## 제안 결합 단계와 의존성

1. 정확도 기준과 평가 절차를 확정한다. config의 수치는 현재 제안 기준이며 사용자 확정값이 아니다.
2. R(2+1)D는 RWF evidence에 더해 label recall 목표를 판단한다. held-out 400개는 이미 한 번 사용했으므로 threshold 튜닝이나 새 후보 고르기에 재사용하지 않는다. 새 checkpoint가 필요하면 grouped train으로 재학습한 뒤 적합한 독립 평가 자료를 준비한다.
3. 통과할 후보만 실제 Linux x86에서 Torch/FP32 ONNX/INT8 ONNX를 같은 조건으로 3회 비교한다. 현재 ARM64 1회 비교는 탐색 결과다.
4. 통과 모델을 하나씩 adapter 뒤에 연결한다. 기본값은 FP32, 설정으로 후보를 선택하며 각 단계에서 기존 JSON schema·점수·이벤트·오류 동작을 확인한다.
5. 단일 모델 E2E를 5분 입력에서 3회 비교하고, 각 추가 후보마다 조합을 별도로 검증한다. 마지막에 60분 및 실제 서버에서 검증하고 model manifest/rollback 정보를 남긴다.

이 순서를 택한 이유는 모델 단독 개선이 전체 임계경로에서 사라질 수 있고, 동시 메모리 및 이벤트 gate가 모델별 측정과 다르게 움직일 수 있기 때문이다. 후보를 한 번에 누적하면 회귀가 생겼을 때 원인을 구분할 수 없다.

## 기준 수치의 의미와 선택 배경

- **속도/메모리 25% 개선:** 첫 계획은 runtime 의존성과 배포 복잡도를 늘릴 만큼의 이득인지 묻기 위해 시간 또는 peak memory 25% 개선을 제안했다. A0 반복 편차를 노이즈 한계로 같이 보도록 했다. 이 기준은 사용자 확정 전이다.
- **점수 Pearson ≥.99, MAE ≤.02 또는 ≤.03, gate flip ≤1%:** Pearson/MAE는 FP32 score를 얼마나 보존했는지, flip은 기존 고정 판정 경계(영상 .5, 음향 .3)를 건너는 clip/patch 비율을 본다. 1%는 임시 허용 비율이며 근거 문서에 별도의 제품 위험 분석은 없다. MAE `.02`(W3 brief)와 `.03`(config)은 충돌하므로 확정 전까지 둘 다 제안값으로 남긴다.
- **CLIP cosine ≥.99 및 컷 일치:** 임베딩 평균 유사도만으로는 cosine threshold `.88` 근처의 후보가 컷을 뒤집는지 알 수 없어 컷 위치·개수 지표를 함께 둔 것으로 읽힌다. 이는 측정 설계에서 역으로 읽은 취지이며, 최종 제품 tolerances는 아니다.
- **RWF violent recall 90%:** 이전 계획에 제안 목표가 있으나 왜 90%였는지 기록에서 근거를 찾지 못했다. 폭력 누락(FN)을 줄이려는 민감도 우선 목표였을 가능성이 크다는 역추론만 가능하다. 이번 평가의 recall `.74`를 threshold 조정으로 끌어올리려면 별도 grouped-train/validation과 독립 test가 필요하며, official val 400개는 재사용하지 않는다.

## 실험 연혁: 무엇을 왜 확인했나

| 순서 | 상황과 질문 | 조건·관측 | 다음 판단 |
|---|---|---|---|
| 계획 수립 (11/24) | 5분 Fusion이 약 351초, peak 약 4.4 GiB였고 어느 단계가 실제 병목인지 분리되지 않았다. 먼저 정확도·시간·메모리를 모델별로 측정하고 한 번에 한 변수만 바꾸기로 했다. | 동일 pilot 영상, CPU 한도 4, 3회 반복을 계획. 도입 가치의 임시 기준으로 시간 또는 peak memory 25% 개선을 뒀다. 이는 복잡한 runtime/배포 경로를 추가할 최소 이득을 요구한 작업 가정이지 확정 기준이 아니다. | FP32 기준 반복과 Phase A 병목 분리를 선행.
| A0 → A0b | 처음엔 기준선이 한 번뿐이라 변동 폭을 몰랐다. A0에서 느린 실행이 보여 모델 성능 탓인지 환경 탓인지 가리려 했다. | A0에는 네트워크가 차단된 컨테이너에서 Hugging Face Hub 재시도 약 69초가 섞였다. offline 환경변수 적용 후 A0b 3회 중앙값 421.5초, 범위 411.2–431.2초. 기존 pilot 기준선 351.3초보다 여전히 약 20% 느렸다. | 재시도 원인은 제거했으나 scene_split 잔차는 미해결. 기준선은 환경이 다른 참고점으로 취급.
| A1 → A2 | 전체 단계 수치만으로는 CLIP/R(2+1)D 중 어디를 최적화해야 하는지 알 수 없었다. 영상에서 모델 추론이 지배적일 거라는 가설도 확인할 필요가 있었다. | 모듈별 단독 측정 후 decode/전달을 분리했다. `video_score` seek/read/RGB가 108.57초, 단계의 약 59.1%; 추론은 약 68–70초. scene_split은 16% 수준의 전달/처리 비용과 offline Hub 대기 영향. | 모델만 빠르게 해도 video_score 단계 이득 상한이 이론상 약 38%다. decoder 실험을 먼저 하자는 근거를 만들었지만 우선순위는 사용자 결정 대기.
| A3 → A5 | 모듈 단독 결과를 실제 pipeline에 그대로 더할 수 있는지, 동시 Whisper/R(2+1)D와 모델 메모리 누적이 어떠한지 확인했다. YAMNet의 thread 수가 여유 CPU를 쓸 수 있는지도 대조했다. | A3 동시 경과 중앙값 245.1초, A4는 GC+trim 직후 RSS 약 1.1 GiB까지 회수. A5의 4 thread audio 단계 중앙값 10.94초, t1 18.87초. 전부 local-amd64 에뮬레이션이며 A4는 개별 모델 참조 수명을 분리하지 않았다. | 동시 실행·할당기 동작이 중요하나 서버 성능 결론은 아님. 현재 baseline도 4 thread.
| B1.1 R(2+1)D 변환 | video_score 추론도 int8이 보존되는지 먼저 알아야 runtime 비용을 쓸 가치가 있었다. 학습 checkpoint와 Fusion 전처리를 고정하고 ONNX FP32가 Torch와 맞는지 확인하려 했다. | ONNX FP32 후 dynamic int8 및 static QDQ per-channel. calibration은 train 200개, seed 42. dense sliding 평가 n=885에서 static MAE .0071, flip 7/885(.79%), dynamic MAE .0246, flip 25/885(2.82%). | static은 당시 임시 기준을 만족했으나 표본은 겹치는 subclip 점수이고 label recall을 말할 수 없었다. dynamic은 뒤집힘 기준 초과.
| B2.1 CLIP 후보 | CLIP embedding 평균만 좋아도 threshold 0.88 근처에서 cut 결과가 달라질 수 있어 MatMul int8 여러 형태를 시도했다. “투영/마지막 block 보존이 도움이 될 것”이라는 가설을 점검했다. | dynamic int8 c1/c2/c3. c3는 마지막 두 MLP block 및 projection을 FP32로 남겼다. fight-30s 로컬 FP32가 과거 기준 12 cuts가 아닌 14 cuts를 냈고 세 번 반복에서도 14로 안정됐다. int8 후보 fight F1 최고 .857, 제안 gate 불통과. | baseline 자체 차이가 재현되므로 플랫폼/decoder 차이를 먼저 설명해야 한다. 임계값을 맞추기 위해 평가 기준을 바꾸지 않는다.
| B3.1 YAMNet 후보 | YAMNet은 pipeline 전체 최고 메모리 이후 실행됐다. 우선 TensorFlow와 ONNX 결과가 같은 패치/클래스 점수를 내는지, int8이 gate를 바꾸는지 확인했다. | TF Hub → ONNX FP32 → dynamic int8. 16 kHz mono, 624 patches, E4 5개 클래스. 평균 \|Δ\| .0030, top-1 92.1%, threshold .3 gate flip 9/624(1.44%); 양성은 11개뿐. TFLite는 미실시. | 평균 오차는 작아도 gate 뒤집힘 임시 1% 기준 초과, 표본도 작아 보류.
| RWF 라벨 평가 (11/27) | 연속 점수 보존만으로 R(2+1)D가 실제 violent/non-violent를 분류하는지 알 수 없었다. 남은 공식 label을 써 정확도 표를 채우되, threshold를 맞춘 인상은 주지 않기로 0.5를 고정했다. | official held-out val 400개, 클래스별 200, 0 decode failure. FP32 acc .8575 / recall .740; static QDQ acc .8575 / recall .740, MAE .00505, flip 0/400. dynamic flip 5/400(1.25%). manifest hash 기록. | static은 현재 config 제안 점수 gate에는 들지만 recall .74이며 운영 목표 미확정. 90% recall은 과거 제안 목표. 400개는 이후 threshold/model 선택에 재사용 금지.
| A7 decoder pilot (11/27) | A2가 seek/read 비중을 드러내자, 모델을 바꾸기 전에 같은 선택 프레임을 순차 디코드하면 얼마나 달라지는지 비교했다. 정확도 동등성을 먼저 확보해야 시간 차이를 해석할 수 있었다. | 57 subclips, seek path 912 selected-frame reads vs one-pass 9,000 frame decode. ARM64 한 쌍: 54.44초→27.10초, 점수 완전 일치, max Δ=0. | 강한 decoder 개선 신호지만 1회/ARM64이므로 생산 서버 gate 아님. Fusion source는 그대로.
| B1.2 / B2.0 탐색 (11/27) | 사용자 요청에 따라 겹치지 않는 로컬 실험을 병렬 제안하고 CPU 경쟁은 직렬 큐로 피했다. B1.1 후보의 대략적 런타임/RSS와 CLIP 기준 재현을 확인하려 했다. | ARM64 한 번씩: Torch FP32 53.09초/1074.7 MiB, ONNX FP32 60.68초/939.5 MiB, static 45.45초/746.1 MiB. CLIP fight-30s는 새 process 3회 모두 14 cuts. | static의 14.4% stage-time·30.6% RSS 신호는 1회 파일럿이며 25% gate나 Linux x86을 판정하지 않는다. CLIP 불일치는 실행마다 랜덤한 게 아니라 환경 기준 차이로 좁혀짐.

## 현재 숫자를 읽을 때의 제약

- `config.json`의 accuracy/speed 수치는 `confirmed:false`다. Config video score MAE ≤.03과 W3 brief MAE ≤.02가 서로 달라 확정 전이다.
- RWF official val에서 static QDQ 점수 보존은 양호하지만 recall은 74%다. 예전 90% 목표를 충족하지 않으며, 이 차이는 “양자화가 FP32를 망가뜨리지 않았음”과 “제품 기준에 맞음”이 별개임을 보여준다.
- CLIP과 YAMNet에 독립 정답 label이 없다. AI 임시 label/임계값 탐색 기록을 최종 정확도로 쓰지 않는다.
- ARM64/local-amd64 수치는 실제 Linux x86 호스트의 CPU kernel, AVX2/VNNI 및 cgroup 환경을 대체하지 않는다.
- dashboard는 실험 결과 74개와 기준선 1개를 표시한다. 행 개수가 통합 모델 수나 production 승인을 뜻하지 않는다.

## 아직 결정이 필요한 항목

1. 임시 accuracy 기준을 확정할지, 특히 R(2+1)D MAE `.02` vs `.03` 중 무엇을 쓸지.
2. R(2+1)D의 운영 recall 목표를 90%로 둘지. 이를 평가하려면 grouped train에서 재학습한 후보와 독립 평가 세트가 필요하다.
3. A6 우선순위: A7 decoder-first를 Linux/runtime 재측정보다 먼저 진행할지, 현재 계획대로 검증된 static QDQ runtime 비교를 계속할지.
4. 실제 Linux x86 서버 CPU 사양/접근 경로. 이것 없이는 runtime 통합 gate를 끝낼 수 없다.

현재 코드에서는 제품 의미가 있는 변경이 없고 모델 파일/requirements도 제품에 추가되지 않았다. 위 gate가 해소된 후에만 `fusion/` adapter·설정 및 단위/E2E 검증을 시작한다.
