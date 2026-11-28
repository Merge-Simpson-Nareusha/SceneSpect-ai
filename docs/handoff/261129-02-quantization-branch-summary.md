# Fusion 양자화 브랜치 인수인계

- 브랜치: `experiment/#45-fusion-quantization`
- 기록일: 2026-11-29
- 대시보드: [양자화 실험 대시보드](../reports/261124-11-quantization-experiments/dashboard.html)
- 전체 구조 SVG: [기존·양자화 구조 흐름도](../reports/261124-11-quantization-experiments/261129-02-quantization-system-flow.svg) · [Mermaid 원본](../reports/261124-11-quantization-experiments/261129-02-quantization-system-flow.mmd)
- 측정 재확인: [환경·원인 미확인 실험 재확인 결과](../reports/261129-01-experiment-provenance/unknown-recheck-report.md)

## 결론

양자화 후보의 실험 품질·크기 자료는 있으나, 제품 runtime 승자는 확정할 수 없다. R(2+1)D static QDQ는 단독 ARM64 1회에서 가장 짧은 모델 stage와 낮은 RSS를 보였지만 시작 load가 7.70이고 반복이 없다. 전체 Fusion 3회 측정은 ARM64 호스트의 Docker `linux/amd64` 에뮬레이션이다. 과거 기준선은 실행 환경 지문이 빠져 직접 속도 비교에서 제외한다. 현재 제품 경로는 Torch / Transformers / TensorFlow이며, ORT 후보는 아직 Fusion에 연결되지 않았다.

## 최선 기록은 기준마다 다름

| 기준 | 관측 결과 | 해석과 제한 |
|---|---|---|
| 단독 R(2+1)D runtime·RSS | Static QDQ INT8: video stage 45.448초, RSS 746.1 MiB | ORT FP32 60.684초 / 939.5 MiB 대비 25.1% / 20.6% 낮음. Torch FP32 53.085초 / 1074.7 MiB 대비 14.4% / 30.6% 낮음. 각 1회, ARM64, 시작 load 7.70–8.73이므로 탐색 결과. |
| RWF-2000 점수 보존 | Static QDQ: Accuracy 85.75%, Macro F1 0.8555, ONNX FP32 대비 flip 0/400 | 400개 공식 validation 평가에서 FP32 ONNX와 지표가 같음. 단일 ARM64 평가이며 속도 gate가 아님. |
| RWF-2000 추론 구간 | Static QDQ: 0.207초/clip | 한 번의 ARM64 측정에서 가장 짧음. 모델 forward 부분만 측정. 반복 성능 보장 아님. |
| RWF-2000 파일 크기 | Dynamic INT8 30.0 MiB | Static QDQ 30.1 MiB와 거의 같고 둘 다 Torch FP32 358.5 MiB보다 작음. 파일 크기는 RSS나 속도와 다른 지표. |
| AIRTLab+VID 라벨 성능 | Dynamic INT8: Accuracy 75.61%, balanced accuracy 76.75%, violent precision 86.43%, recall 72.06%, F1 78.59%, AUROC 0.8307 | 해당 표본의 최상 지표가 많지만 flip은 10/697 = 1.43%. 제안된 1% 제한 초과. 데이터 출처 차이가 있으므로 다른 split 결과와 합산하지 않음. |
| Static QDQ AIRTLab+VID | Accuracy 74.61%, balanced accuracy 76.09%, violent precision 86.57%, recall 69.98%, F1 77.39%, AUROC 0.8258, flip 3/697 = 0.43% | Flip 비율과 점수 drift는 더 작지만 label metric은 dynamic보다 낮음. 허용 기준 확정 전 제품 우승 후보로 단정하지 않음. |
| 전체 Fusion runtime | A0c wall 중앙값 414.38초 (408.82–422.36초) | ARM64 host의 amd64 에뮬레이션에서 3회. Linux x86 서버 runtime 결과가 아님. 역사적 351.3초 baseline은 환경 누락. |

## 지표의 뜻

- **Accuracy**: 전체 정답 비율. 클래스 불균형이 있으면 다수 클래스에 치우칠 수 있다.
- **Balanced accuracy**: 클래스별 recall의 평균. 폭력/비폭력 표본 수가 달라도 각 클래스를 같은 비중으로 본다.
- **Violent precision / recall**: 폭력이라고 예측한 것 중 실제 폭력의 비율 / 실제 폭력 중 찾아낸 비율.
- **F1 / Macro F1**: precision과 recall의 조화평균 / 클래스별 F1 평균.
- **AUROC**: 모든 threshold에서 양·음성 분리 성능을 요약. 운영 threshold의 실제 오류율은 별도 확인해야 한다.
- **Pearson / MAE**: 양자화 점수가 FP32와 선형적으로 함께 움직이는 정도 / 점수의 평균 절대 편차. label 정확도와 동일한 지표가 아니다.
- **Flip rate**: 고정 threshold를 적용했을 때 FP32와 양자화본의 판정이 바뀐 입력 비율.
- **초/clip, stage seconds**: 구간에 따라 모델 forward 또는 처리 stage 시간. 측정 범위를 확인해야 한다.
- **Wall seconds**: 프로세스 시작부터 종료까지의 바깥 경과 시간. stage/`elapsed_s`와 범위가 다를 수 있다.
- **RSS / peak MiB**: 프로세스가 실제로 점유한 상주 메모리의 관측값.
- **모델 파일 MiB**: 저장 공간. runtime 메모리나 처리 속도와 직접 같은 값이 아니다.

## Fusion 판정 경로

현재 시스템은 CLIP이 장면 cut 후보를 만들고, R(2+1)D가 shot별 visual score를 계산한다. 오디오는 16 kHz mono WAV를 공유하며 Whisper 전사는 결과 맥락에 붙고 violence 판단 자체에는 쓰이지 않는다. YAMNet patch score는 audio support를 만든다. 같은 shot에서 visual candidate(기본 threshold 0.5)와 audio support(임시 threshold 0.3)가 함께 성립한 `audio_supported` event만 표시한다. 0.3은 validation으로 보정되지 않은 임시 가정값이다.

양자화 후보는 각각 CLIP dynamic INT8 MatMul, R(2+1)D static QDQ per-channel INT8, YAMNet dynamic INT8이다. 전처리·후처리·동일 shot gate·결과 JSON 계약을 보존하며, 정확도 → Linux x86 반복 runtime/RSS → 후보별 통합 → E2E 순서로 확인한 뒤 하나씩 연결해야 한다.

## 대시보드에 보존한 성능 표

현재 dashboard의 실험별 표를 생략하거나 합치지 않고 유지했다. 주요 표는 진행표, 반복 중앙값·범위·기준선 비교, 동시 메모리/CPU 시계열, 전달 오버헤드, 후보별 accuracy delta, 양자화 후보 크기/정확도/runtime, 실행 환경 배지다. 각 표의 단위와 한계는 대시보드의 읽는 방법 및 각 표의 주석을 확인한다.

`elapsed_s`(측정 내부 처리 구간)와 raw 결과의 `wall_s`(프로세스 바깥 경과 시간)는 다른 계측 범위다. 대시보드의 A0c 요약은 전자를, 재측정 보고서의 A0c 414.38초 중앙값은 후자를 사용한다. 두 수치를 직접 비교하지 않는다.

## 미완료 gate

1. 정확도 기준과 acceptable flip/recall 하한 확정
2. 정확도 통과 후보의 Linux x86 반복 runtime·RSS 비교
3. 단일 backend 통합과 동일 입력 회귀 확인
4. 조합 실험 및 장시간 Fusion E2E 검증

이 인수인계 문서는 결과 설명용이며 제품 backend를 변경하지 않는다.
