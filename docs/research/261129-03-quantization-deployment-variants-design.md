# 양자화 배포판 분리 설계 초안

- 상태: 구현 기준 확정 — FP32 기준판과 static QDQ 효율 후보판을 분리한다.
- 날짜: 2026-11-29
- 기준 브랜치/커밋: `experiment/#45-fusion-quantization` / `1a2eaa1`
- 관련 결과: [라벨 영상 평가 기록](../reports/261128-02-quantization-labeled-video-experiment-record.md), [양자화 정확도 계획](../plans/261125-01-quantization-accuracy-followup-plan.md), [현재 전체 흐름도](../reports/261124-11-quantization-experiments/261129-02-quantization-system-flow.svg)

## 의도

정확도 하락을 허용하지 않는 기준 코드와, 관측상 효율 후보인 양자화 코드를 서로 다른 브랜치에서 검토할 수 있게 한다. 제품 구조와 코드 차이, 모델 결과를 만든 코드·입력·threshold·보정 조건을 한 배포 대시보드와 SVG에서 설명한다. 이번 작업은 runtime 성능을 다시 측정하지 않는다.

## 선택지와 권장안

1. **FP32 안전판 + static QDQ 후보판 (권장):** 안전판은 현재 Fusion의 FP32 inference를 그대로 둔다. 후보판은 R(2+1)D만 ONNX Runtime static QDQ per-channel INT8로 바꾸며 기본 실행은 계속 Torch FP32로 둔다. 별도 flag로 opt-in할 수 있게 하되, dashboard에서는 정확도 검증을 통과하지 못한 실험 코드라고 표시한다. 절대 정확도 무하락을 거짓으로 약속하지 않고도 요청한 두 코드를 나눌 수 있다.
2. **양자화 후보를 바로 배포판으로 지정:** 후보마다 데이터셋별 정확도 하락이 있어 요구사항과 충돌한다. 채택하지 않는다.
3. **FP32와 양자화를 함께 실행해 출력이 다른 경우 FP32 사용:** 출력 일치에 가까운 보호는 가능하지만 두 모델을 모두 실행해 효율 목표를 훼손하며, 실제 정답 정확도까지 보장하지는 않는다. 이번 구현에서 제외한다.

## 근거와 버전 선정

- R(2+1)D static QDQ는 RWF-2000 official validation에서 FP32와 Accuracy 85.75%, recall 74.0%를 유지했고 flip은 0/400이었다. 하지만 AIRTLab+VID에서는 ONNX FP32 74.75%에서 74.61%로 0.14 percentage point 낮아졌고, VID 단독에서도 81.99%에서 81.61%로 낮았다. 따라서 static QDQ도 전 데이터 무하락판이 아니다.
- R(2+1)D dynamic INT8은 AIRTLab+VID에서 75.61%로 FP32의 74.75%보다 높았지만, RWF에서는 85.50%로 FP32 85.75%보다 낮았다. 전 데이터 무하락 후보가 아니다.
- static QDQ는 현재 실험 중 모델 파일 감소와 단독 ARM64 pilot stage/RSS에서 가장 효율적인 관측 신호를 보였기에 **효율 후보 코드판**으로 선정한다. 단회·고부하 ARM64 기록은 우승 또는 배포 성능 결론으로 다시 사용하지 않고, 향후 runtime 계획에서 재측정한다.
- 따라서 “정확도 무하락”은 현재 데이터에서 확인할 수 있는 양자화 방식이 아니라, 기존 FP32 inference를 보존하는 코드판으로 정의한다. 새 입력 분포까지 수학적으로 보장한다는 의미로 쓰지 않는다.

## 코드 범위와 고정할 것

### 코드판 A — 정확도 무하락 기준판

- 기준 `fusion/` 경로를 유지한다: CLIP/scene split, Torch R(2+1)D, TensorFlow Hub YAMNet, Whisper.
- sampling, `preprocess_video`, shot/subclip max 결합, visual threshold 0.5, audio threshold 0.3, 동일 shot visual AND audio gate, 결과 JSON 계약을 바꾸지 않는다.
- 이 판은 양자화판이 아니다. 현재 양자화 후보 중 모든 평가 split에서 label accuracy 감소가 없다고 증명된 모델이 없기 때문이다.

### 코드판 B — 효율 후보판

- R(2+1)D 실행부만 Torch checkpoint에서 ONNX Runtime CPU static QDQ per-channel INT8로 선택 가능하게 한다.
- 기존 sampler, `preprocess_video`, 16-frame input, logits→softmax violent score, subclip max→shot score, threshold와 event gate는 보존한다. 이들을 함께 바꾸면 출력 변화의 원인을 분리할 수 없다.
- CLIP dynamic INT8은 scene-cut F1 제안 기준을 통과하지 못했고 FP32 reference 차이도 해소되지 않아 교체하지 않는다.
- YAMNet dynamic INT8은 임시 audio gate 0.3에서 9/624 (1.44%)가 뒤집히고 audio ground truth가 부족해 교체하지 않는다.
- Whisper는 양자화 후보가 없고 폭력 판정 모델이 아니므로 고정한다.
- ONNX 파일은 저장소의 로컬 전용 `runs/` 산출물로 남긴다. 배포 선택 시 model path와 SHA-256을 명시하고 파일 누락·세션 생성 오류는 기존 FP32 경로로 안전하게 되돌리거나 실행을 실패시킨다. 조용한 backend 변경은 허용하지 않는다.

## 대시보드와 산출물

- 배포 대시보드: 현재 Fusion / 정확도 무하락 기준판 / static QDQ 효율 후보판 3열 비교.
- SVG: 입력부터 모델·전처리·score aggregation·threshold·evidence gate·JSON output까지 세 경로의 실제 코드 경계와 동일/변경 항목을 표시한다. 결과 생성 근거(스크립트, model artifact, input/manifest, threshold, calibration data, runtime)를 함께 표기한다.
- 결과 표에는 데이터셋·표본 수·label accuracy/recall·FP32 score flip을 포함하고, 양자화 전/후와 실제 정답 라벨 비교를 구분한다. efficiency 후보를 “무하락”이라고 표시하지 않는다.
- 성능 수치·비교는 별도 페이지에 둔다. 이번에는 해당 페이지를 위한 계획만 작성하며 실행시간·RSS를 다시 측정하지 않는다.
- 별도 실험 계획: [runtime 재측정 계획](../plans/261129-03-quantization-runtime-remeasurement-plan.md).

## 브랜치 제안

- `experiment/#45-quantization-no-regression`: FP32 기준판 및 그 판의 배포 안내.
- `experiment/#45-quantization-efficiency`: R(2+1)D static QDQ opt-in 구현 및 조건부 배포 안내.
- 두 branch의 기준점은 현재 `experiment/#45-fusion-quantization`의 `1a2eaa1`이다. 기존 dirty/untracked 실험 산출물은 staging·삭제·이동하지 않는다.
- 저장소 Git 규칙에 따라 dirty checkout에서 브랜치를 전환하지 않는다. 브랜치는 이 기준 커밋에서 분리하며, 격리 clone에서 후보 코드를 작성한다. branch merge/push/PR은 이번 범위가 아니다.

## 이번 범위 밖

- 새 runtime·RSS 성능 측정, Linux x86 비교, 전체 Fusion E2E 성능 판정.
- accuracy threshold tuning, 학습·보정 데이터 재선정, test split 재사용.
- CLIP/YAMNet/Whisper quantization 통합과 전체 조합 후보 선정.
- 양자화 모델의 무조건적인 정확도 무하락 선언 또는 제품 배포 승인.

## 검토가 필요한 기준

이 기준에 따라 코드판 A에 기존 FP32를 그대로 두고 코드판 B에 R(2+1)D static QDQ 선택 경로를 추가한다. 후보 branch 기본 실행은 기존 Torch FP32이며, ORT 경로는 명시적으로 선택해야 한다. 정확도 gate 통과 전에는 제품 배포로 승격하지 않는다. 별도 성능 재측정은 후속 계획으로 관리한다.
