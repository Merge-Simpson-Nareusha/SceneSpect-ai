# Fusion FP32·Static QDQ E2E 재실험 결과

## 판정 요약

원본 영상 약 0.981 GB(폭력·비폭력 각 35분)를 같은 macOS ARM64 CPU에서 FP32와 Static QDQ로 각각 세 번 처리했다. 모든 최종 실행이 성공했고, 측정 wall time 중앙값은 FP32 13분 51초, QDQ 14분 18초였다. 이 호스트의 전체 Fusion 처리에서는 QDQ가 더 빨라지지 않았다(QDQ 중앙값 +3.3%). 영상 추론 stage 중앙값도 FP32 9분 46초, QDQ 10분 10초로 QDQ가 +4.2% 길었다.

같은 첫 반복에서 비교 가능한 18개 window score는 MAE 0.00326, Pearson 0.99988, threshold 0.5 판정 변화 0개였다. source-level label proxy 기준 두 판의 accuracy는 94.44%로 같았다. 이는 폭력 영상 하나와 비폭력 영상 하나만으로 계산한 탐색 결과이며, 숏별 사람 검수 정답이나 성능 무하락 증거가 아니다.

**결정:** 이 실험에서 속도 이점은 확인되지 않았다. QDQ 파일이 작다는 사실(30.1 MiB 대 체크포인트 358.6 MiB)은 확인했지만, 현재 M5 CPU E2E 속도 결론이나 Linux/CUDA 배포 성능으로 일반화할 수 없다.

## 비교 대상과 입력

| 항목 | 값 |
|---|---|
| FP32 입력 | 폭력 격투 경기 35분, 473,127,370 bytes |
| 비폭력 입력 | 서울 야간 산책 35분, 507,590,995 bytes |
| 전체 원본 | 980,718,365 bytes (0.981 GB, 약 935.3 MiB), 오디오 포함 |
| 입력 SHA-256 | manifest의 개별 파일 해시 참조 |
| 사용 권한·출처 | 사용자 확인 권한, YouTube 출처별 메타데이터는 [`manifest.csv`](../../data/261130-03-fusion-e2e-benchmark/manifest.csv)와 [데이터 안내](../../data/261130-03-fusion-e2e-benchmark/README.md)에 기록 |
| FP32 기준 | `deploy` snapshot, commit `c7ca6981e422a3841f3de6f64aa9ff6ba07d70f3`; checkpoint 376,061,593 bytes, SHA-256 `6893832eb570a4cfd8fe1fdcc75fbe5f225baaeb9ee64d5bb1822f31a514fcdf` |
| Static QDQ | `feature/#45-quantized-fusion-deploy` snapshot, commit `0216aed0ee2861c4635974f1be42b1d6b3221176`; ONNX 31,573,186 bytes, SHA-256 `07b4bc8ebff1932c8cff31069f214dc3d4f1da75b77539b0b93c42fc06438328` |
| 모델 파일 크기 | FP32 checkpoint 358.6 MiB, QDQ ONNX 30.1 MiB, 파일 기준 91.6% 감소 |

두 소스 snapshot의 Fusion 전처리·숏 처리·오디오·결과 경로는 유지하고 영상 backend만 교체했다. FP32는 Torch checkpoint, QDQ는 ONNX Runtime CPU static QDQ INT8 per-channel을 사용했다. 두 경로 모두 threshold 0.5, 동시 요청 1개, `OMP_NUM_THREADS=10`, Whisper CPU 6 thread를 사용했다. ONNX Runtime session은 코드에서 thread 수를 직접 지정하지 않고 runtime 기본값을 사용한다(호스트의 물리 코어 수 10). 입력 파일을 합본으로 만들지 않고 각 35분 파일을 독립 실행했다.

### 실행 순서

각 모델을 별도 5분 입력으로 한 번 warm-up한 뒤, 각 입력·모델 조합을 세 번 측정했다. 같은 입력의 모델 순서를 반복마다 뒤집었다.

| 반복 | 폭력 영상 | 비폭력 영상 |
|---|---|---|
| 1 | FP32 → QDQ | QDQ → FP32 |
| 2 | QDQ → FP32 | FP32 → QDQ |
| 3 | FP32 → QDQ | QDQ → FP32 |

총 12회 측정, 동시 모델 프로세스 없음. 성공 실행 원장과 상세 JSON은 로컬 전용 `runs/quantization/fusion-e2e-261130/` 아래에 있다.

## 분류 및 점수 보존

첫 번째 측정 반복에서 나온 18개 window(폭력 출처 2개, 비폭력 출처 16개)에 원본 영상 source label을 적용했다. 영상 전체를 폭력/비폭력으로 간주한 proxy이므로 분류 지표는 참고값이다.

| 지표 | FP32 | Static QDQ |
|---|---:|---:|
| Accuracy | 94.44% | 94.44% |
| Balanced accuracy | 75.00% | 75.00% |
| 폭력 precision | 100.00% | 100.00% |
| 폭력 recall | 50.00% | 50.00% |
| 폭력 F1 | 66.67% | 66.67% |
| AUROC | 0.6250 | 0.6250 |
| 비교 window 수 | 18 | 18 |
| FP32 대비 score MAE | — | 0.00326 |
| FP32 대비 score Pearson | — | 0.99988 |
| threshold 0.5 판정 변화 | — | 0 / 18 |

폭력 출처가 하나뿐이고 positive window도 2개뿐이어서 recall·AUROC의 표본 불확실성이 크다. 이 표만으로 일반화 정확도를 판단하지 않는다.

## 처리 시간과 자원

벽시계 시간은 프로세스 시작부터 출력 JSON 생성까지, CPU time은 user+system 합이다. E2E percentile은 모델별 여섯 실행(두 입력 × 세 반복)의 경험적 분포이며 서비스 요청 latency의 p95 보증이 아니다.

| 지표 | FP32 | Static QDQ | QDQ 대 FP32 |
|---|---:|---:|---:|
| E2E wall p50 | 831.0초 (13:51) | 858.0초 (14:18) | +3.3% 느림 |
| E2E wall p95 (6개 실행 관측) | 1,369.5초 | 1,353.4초 | 비교 표본이 작음 |
| video score stage p50 | 585.6초 (9:46) | 610.2초 (10:10) | +4.2% 느림 |
| scene split p50 | 207.6초 | 209.7초 | 비슷함 |
| speech transcription p50 | 140.4초 | 124.0초 | QDQ 실행에서 변동이 큼 |
| audio events p50 | 16.3초 | 17.1초 | 비슷함 |
| CPU time p50 | 2,481초 | 2,550초 | +2.8% |
| CPU 평균 코어 사용 | 3.01 cores | 3.27 cores | QDQ가 높음 |
| Peak RSS p50, 원장 전체 | 2,141 MiB | 2,450 MiB | QDQ가 +14.4%로 기록 |
| Peak RSS p50, process-tree 샘플만 | 2,141 MiB | 2,308 MiB (4회) | QDQ 마지막 두 회는 직접 비교 제외 |

macOS PID 열거 권한 문제로 QDQ 세 번째 반복 두 건의 peak RSS/CPU 집계 범위가 `process_only_permission_denied`로 낮아졌다. 이 값은 Fusion process 자체만 포함한다. 그래서 RSS 전체 중앙값을 완전한 동등 범위 비교로 해석하면 안 된다. 하위 프로세스 포함 네 QDQ 실행의 RSS 중앙값도 별도로 표시했다. GPU 사용률과 VRAM은 CUDA가 없어 N/A다.

| 모델 / 입력 | r1 wall | r2 wall | r3 wall | r1/r2/r3 video stage |
|---|---:|---:|---:|---:|
| FP32 / 폭력 | 617.8초 | 580.3초 | 787.7초 | 417.4 / 355.0 / 474.9초 |
| QDQ / 폭력 | 881.2초 | 484.4초 | 405.5초 | 595.1 / 303.6 / 223.1초 |
| FP32 / 비폭력 | 1,419.8초 | 1,218.6초 | 874.3초 | 1,134.0 / 977.2 / 696.3초 |
| QDQ / 비폭력 | 1,425.0초 | 1,138.6초 | 834.8초 | 1,060.6 / 866.7 / 625.3초 |

반복 변동 폭이 커 입력·캐시·장면 구성의 영향이 보인다. 반복별 순서는 counterbalanced 했지만 소규모 원본 세트로 서비스 부하나 여러 장비의 성능을 추정할 수 없다.

## 실행 환경

| 항목 | 값 |
|---|---|
| OS / architecture | macOS 26.4 / arm64 |
| CPU / RAM | Apple M5, 물리·논리 10 cores / 16 GiB |
| GPU | CUDA GPU 없음; Fusion CLI CPU 경로 |
| Python | 3.12.0 |
| PyTorch / ONNX Runtime | 2.14.0 / 1.32.0 |
| OpenCV / Transformers | 4.14.0.94 / 5.22.1 |
| faster-whisper / CTranslate2 | 1.2.1 / 4.8.3 |
| TensorFlow / TF Hub | 2.20.0 / 0.16.1 |
| 배포 형태 | 로컬 native Fusion CLI, queue/API/HTTP 부하 제외 |

따라서 이 실측은 앞선 “에뮬레이션 · 속도 결론 불가” 측정과 다른 점이 있다. 이번 값은 현재 ARM64 CPU에서 실제로 실행한 CLI 처리 시간이다. 다만 타깃 Linux x86 또는 CUDA GPU에서 실행한 결과가 아니고 서비스 queue·동시 요청도 포함하지 않아, 타깃 배포 성능은 여전히 결론 낼 수 없다.

## 실패·무효 실행 기록

- QDQ 폭력 r3 첫 실행은 별도 외부 FP32 전체 pipeline이 겹쳐 timing이 오염되어 무효 처리했다. 간섭 종료 확인 후 같은 조건으로 다시 실행했다.
- QDQ 비폭력 r3 첫 실행도 외부 CPU 작업과 process pause가 겹쳤고 FFmpeg `partial file` 경고 및 16개 중 15개 window만 기록해 무효 처리했다. 같은 입력으로 재실행해 16개 분석 구간을 완료했다.
- QDQ 폭력 r3 재시도 한 번은 macOS `psutil.Process.children()`의 PID 열거 `PermissionError`와 HuggingFace Hub DNS 재시도로 monitor가 종료되어 출력 JSON이 없었다. runner가 권한 오류 시 process-only 자원 측정으로 넘어가도록 수정했고, HuggingFace 모델 캐시는 오프라인 사용으로 고정해 재실행을 완료했다.
- 첫 warm-up 설정에서 입력 경로 오류가 있었고 절대 경로로 수정해 두 모델 warm-up을 성공시켰다.
- 무효 실행은 `runs/quantization/fusion-e2e-261130/invalid-runs.jsonl` 및 `invalid/` 아래 원본 로그에 보존했다. 최종 요약 통계에는 포함하지 않았다.

## 재현 파일

- 실행 계획: [`261130-03-fusion-e2e-benchmark-execution-plan.md`](../plans/261130-03-fusion-e2e-benchmark-execution-plan.md)
- 정량화 결과 원장: `runs/quantization/fusion-e2e-261130/summary.json` (로컬 전용)
- 입력/권한 manifest: [`manifest.csv`](../../data/261130-03-fusion-e2e-benchmark/manifest.csv)
- 복합 입력을 사용한 과거의 별도 2회 실험: [`261130-04-fusion-e2e-results.md`](261130-04-fusion-e2e-results.md); 입력 구성과 프로토콜이 다르므로 본 보고서와 통합 집계하지 않았다.
- 아직 측정하지 않은 서버/API·컨테이너·동시 부하 도메인: [`양자화 Fusion BE 연동 API 계획`](../plans/261130-04-quantized-fusion-be-api-plan.md). 운영 CPU/GPU와 BE endpoint가 확정된 뒤 별도 장비에서 측정해야 한다.
