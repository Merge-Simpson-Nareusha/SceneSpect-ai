# Phase A 후속 분석 및 다음 gate

> 이후 A7/B1.2/B2.0 및 RWF label 결과를 포함한 전체 흐름은 [결합 설계·연혁 보고서](261128-01-quantization-integration-and-experiment-history.md)를 참조한다.

- 작성일: 2026-11-27
- 역할: 성능·메모리 분석가 (기존 에이전트 페르소나)
- 입력: 검증 통과한 A0b, A1–A5 결과와 기존 요약. JSON 원본이 수치의 출처다.
- 환경 주의: A3–A5는 `local-amd64`로 기록된 로컬 에뮬레이션 결과다. Linux x86 처리량 결론으로 해석하지 않는다.

## A0b–A5 감사

`harness/validate_result.py`에서 A0b 3개, A3 3개, A4 3개, A5 13개 결과(스레드 1–4, t1 추가 r07)가 모두 PASS했다. 다만 스키마 통과와 실행 조건 통과는 별도다. A5 t1 r02는 기록된 시작 load가 8.41로 계획의 `<6` gate를 넘었으므로 유효 반복에서 제외하고, 같은 조건 r07을 추가했다. t1 유효 반복은 r01/r03/r07 총 3회다.

| 작업 | 관측값 (중앙값 [최솟값, 최댓값]) | 해석 |
|---|---|---|
| A0b FP32 기준 | 전체 421.53 [411.20, 431.17]초; scene_split 165.67 [153.43, 173.04]초; cgroup peak 4,270 [4,059, 4,298] MiB | 3회가 서로 약 ±2.4% 범위로 모인다. 기존 파일럿 351.26초 대비 전체는 약 +20.0%, scene_split 중앙값은 기준 112.75초 대비 약 +46.9%다. A0b는 새 측정 기준으로 쓸 수 있으나 기존 기준선과의 환경 차이는 남는다. |
| A3 동시 Whisper + R(2+1)D | 경과 245.07 [244.39, 262.22]초; 단계 Whisper 90.90 [84.96, 91.89]초, video_score 245.06 [244.38, 262.20]초; RSS peak 3,512.8 [3,453.9, 3,535.8] MiB | A1의 두 모듈 단독 중앙값 합(47.3+183.8=231.1초)보다 동시 실행 경과가 약 6% 길다. A3가 A1과 완전히 같은 벤치 harness는 아니므로 방향성 비교다. 동시 구간 메모리 피크도 큼. |
| A4 GC 경계 | 파이프라인 RSS peak 4,239.9 [4,176.1, 4,428.7] MiB; 두 모델 병렬 단계 종료 직후 명시적 `gc.collect`/`malloc_trim` 후 RSS 1,093–1,179 MiB | 명시적 정리 직후 RSS가 약 2.3–2.6 GiB 줄었다. 회수 가능한 메모리가 있음을 보이나, 각 모델 단위의 참조 수명이나 자동 해제 시점을 분리한 실험은 아니다. |
| A5 YAMNet 스레드 | 유효 audio_events 단계: t1 18.87 [13.18, 24.09]초 (n=3); t2 11.52 [11.40, 12.02], t3 11.28 [10.91, 12.01], t4 10.94 [9.76, 11.88] (각 n=3) | t4는 t1 중앙값보다 42.0% 짧다. 네 조건 모두 3회이며, 기존 파이프라인 기준은 이미 4 thread다. 로컬 에뮬레이션 비교로만 해석한다. |

## 우선순위 판단

1. 기존 A2 결과에서 `video_score` 디코딩·읽기 비용이 단계 시간의 약 59%였다. 이 요인은 양자화 변환보다 앞서 개선 후보로 검토할 크기다.
2. A4는 큰 메모리 감소 가능성을 보였지만 명시적 GC와 allocator trim을 함께 적용했다. 제품 경로에서 같은 회수 효과를 얻는다고 단정할 수 없다.
3. A3는 동시 실행이 Whisper 구간을 늘리고 RSS를 높이는 양상을 보였다. 그러나 로컬 에뮬레이션·호스트 부하와 A1 하네스 차이가 있어 절대 성능 판단에는 쓰지 않는다.
4. A5에서 t4가 가장 짧았고, t1 r02 gate 위반은 제외 후 r07로 유효 반복을 세 번 확보했다. 현 기준선은 이미 4 thread다.

## A2 구현 경로 대조 및 작업 순서 권고

`fusion/visual.py`에서 `score_windows`는 pilot-5min의 57개 subclip 각각에 `_read_frames`를 호출한다. 각 호출은 16개 frame index마다 `cap.set(CAP_PROP_POS_FRAMES, idx)`와 `cap.read()`를 반복하므로 912회의 seek/read 요청이 생긴다. A2에서 측정한 seek/read/RGB 변환은 중앙값 108.57초(183.8초 video_score 단계의 59.1%), 전처리는 추가 2.26초, 추론은 약 68–70초다. `shot_split`도 같은 입력을 별도 `VideoCapture`로 읽지만, 두 단계 사이 프레임 재사용의 절감량은 아직 측정되지 않았다.

이 구성에서 양자화가 모델 추론만 바꾸고 디코드·전처리는 그대로 둔다고 보면, 추론 시간을 0으로 만들어도 현재 video_score 단계의 최대 약 38%만 줄일 수 있다. 25% 단계 개선을 내려면 추론 부분을 대략 3분의 2 이상 줄여야 한다(모델 로드 비용이나 ONNX 초기화 차이는 이 단순 상한 계산에서 제외). 이는 예측치이지 양자화 측정 결과가 아니다.

따라서 근거 기반 권고는 **R(2+1)D runtime 비교 전에 디코더 전략을 분리 측정**하는 것이다. 기존 frame 추출과 동일한 인덱스·텐서를 유지하면서 현재 per-frame seek 경로와 순차 디코드/선택 frame 재사용 경로를 비교하면, 병목 개선 여지와 양자화 runtime 측정의 ROI를 함께 판단할 수 있다. 단, 이 권고를 우선순위 결정으로 확정하지 않았다. 사용자 선택 및 accuracy gate가 남아 있다.

A5 t1 대체 run r04–r06은 JSON을 만들지 못했다. r04/r06은 sandbox Docker socket 권한 거부, r05는 wrapper의 필수 `--module` 전달 누락으로 실패했다. 이를 막기 위해 `run_pipeline.py`가 `--wrap wrap_module`에 `--module`을 자동 전달하도록 수정했다. 새 사이클의 r07은 load gate와 schema를 통과했다. 실패 로그는 `_raw/A5-fp32-t1-pilot-5min-r04..r06/`에 보존한다.

Phase A의 근거는 우선순위에 **재검토가 필요함**을 보여준다. 특히 video_score의 중복 디코딩 비용을 다루지 않고 R(2+1)D 단독 속도만 측정하면 전체 지연 개선의 상한을 오해할 수 있다. 저장소 실행 지시서는 A6에서 우선순위가 달라지면 `needs-user`로 멈추도록 정하므로, 다음 중 하나를 사용자 결정으로 선택하기 전에는 runtime 비교를 시작하지 않는다.

- 기존 순서 유지: 정확도 gate를 마친 R(2+1)D static QDQ의 Linux x86 runtime 측정으로 진행.
- 병목 순서 우선: 별도 계획으로 video decode 비용/중복 제거 가능성을 먼저 조사하고 양자화 runtime은 뒤로 미룬다.

## 정확도 및 런타임 선행 gate

- 제안 정확도 기준은 현재 `config.json`에 작업 가정으로만 기록되어 있고 사용자 확정값이 아니다.
- R(2+1)D static QDQ는 0.5 뒤집힘 7/885(0.79%)로 경계에 가깝고, 겹치는 슬라이딩 윈도 중심 평가이며 label 기반 AUC/recall은 없다.
- CLIP 양자화 후보는 기존 FP32 기준 컷 결과 자체가 13숏 대 15숏으로 흔들려 hold다.
- YAMNet은 gate 뒤집힘 9/624(1.44%), 양성 표본 11개로 hold다.
- 후속 accuracy 계획은 독립 label 평가 split과 기준 결정이 끝날 때까지 runtime 대상 확정을 금한다. 이에 따라 B1.2–B3.4와 Fusion 통합은 보류한다.

## 검증 및 출처

- 결과 검사: `harness/validate_result.py` — A0b 3/3, A3 3/3, A4 3/3, A5 13/13 PASS. 측정 원본의 stage·elapsed 값이 표준 JSON과 22/22회 일치. A5 t1 r02는 load gate 초과라 요약 계산에서 제외; r07은 시작 load 4.45, fingerprint load 4.65, 스레드 env=1, lock held=true.
- 대시보드: `dashboard/build_dashboard.py`로 64개 결과 snapshot 재생성, A5 load gate 메모 포함. HTML의 현재 상태 텍스트 검사는 통과했으며 시각 검토는 미실시. 정확도·우선순위 결정 뒤 최종 갱신이 필요하다.
- A0b: `docs/reports/261124-11-quantization-experiments/results/A0b-fp32-pilot-5min-r01..r03.json`
- A3: `docs/reports/261124-11-quantization-experiments/results/A3-fp32-concurrent-pilot-5min-r01..r03.json`
- A4: `docs/reports/261124-11-quantization-experiments/results/A4-fp32-membound-pilot-5min-r01..r03.json`
- A5: `docs/reports/261124-11-quantization-experiments/results/A5-fp32-t{1..4}-pilot-5min-r01..r03.json` plus `A5-fp32-t1-pilot-5min-r07.json`
- 기존 A1/A2 분석: `results/A1-summary.md`, `results/A2-summary.md`; 정확도 gate: `docs/plans/261125-01-quantization-accuracy-followup-plan.md`.
