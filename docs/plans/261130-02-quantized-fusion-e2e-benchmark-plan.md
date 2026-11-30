# Fusion FP32·static QDQ E2E 비교 계획

- 상태: 권리 사용 허가 확인됨 · 영상 파일 및 출처 manifest 대기
- 비교 브랜치: `deploy` FP32 기준판 / `feature/#45-quantized-fusion-deploy` static QDQ판
- 목적: 같은 라벨 입력으로 판정 품질과 실제 Fusion 처리 시간·자원 차이를 비교

## 입력 구성

- YouTube에 사용자가 직접 올린 영상을 YouTube Studio에서 내려받았거나, 업로더가 공식적으로 제공한 다운로드 파일만 사용한다. 원본 URL, 업로더, 제목, 라이선스/허가 근거와 내려받은 날짜를 manifest에 남긴다.
- 사용자가 영상 사용 허가를 확보했다고 전달했다. 각 원본에 대해 허가 범위와 근거, 허가자/업로더, 실제 파일 확보 경로를 manifest에서 확인한 뒤 평가에 포함한다. 허가는 임의의 플랫폼 접근 제한 우회 다운로드를 뜻하지 않는다.
- 폭력·비폭력 두 클래스를 균형 있게 구성한다. 목표는 두 클래스 파일 합계 약 1 GB이며, 원본 영상의 시작·끝 시각, 클래스 라벨, 결과 파일의 구간을 연결하는 manifest를 함께 만든다.
- 편집·재인코딩이 있으면 코덱, 해상도, FPS, 오디오 처리와 source-to-output 구간을 기록한다. 평가용 파일은 Git에 넣지 않고 로컬 전용 `data/261130-02-quantized-fusion-e2e-benchmark/`에 둔다.
- 각 클래스 안에 여러 원본을 넣어 한 원본 장면이 표본 수를 부풀리지 않게 한다. source group과 클래스별 표본 수·재생 시간을 보고한다.

## 고정 조건과 측정값

| 영역 | 기록할 값 | 해석 |
|---|---|---|
| 모델 품질 | Accuracy, balanced accuracy, violence precision/recall/F1, AUROC | 라벨 구간의 R(2+1)D 점수로 평가한다. 폭력 미탐은 recall로 따로 확인한다. |
| FP32 대비 점수 변화 | score MAE, Pearson 상관, threshold 0.5 판정 뒤집힘 수/비율 | 라벨 정답률과 별개인 출력 보존 정도다. |
| E2E 지연 | 입력별 전체 wall time의 중앙값·p95, Fusion stage별 시간 | 모델 추론 시간과 CLIP/오디오/전사 등 나머지 Fusion 비용을 구분한다. |
| 하드웨어 | 프로세스 peak RSS, CPU time·평균 사용률, GPU 최대 메모리·사용률 | GPU가 없는 실행은 `미사용/측정 불가`로 쓴다. |
| 모델 크기 | FP32 checkpoint와 INT8 ONNX 파일 크기 | 디스크 크기이며 실행 RAM을 대신하지 않는다. |

양 버전은 같은 입력 manifest·가중치 출처·16-frame sampling·preprocess·threshold 0.5·동시 worker 수로 실행한다. 평가 표본으로 threshold나 calibration을 조정하지 않는다. 한 번 warm-up 후 버전별 3회 반복하고, 입력마다 실행 순서를 번갈아 측정한다. 원본 비디오 ID로 결과를 짝지어 비교한다.

## 최소 환경 정보

대시보드에는 OS/아키텍처, CPU·GPU 이름(없으면 없음), RAM, Python·Torch·ONNX Runtime 버전, CPU thread 수, 모델 SHA-256, 입력 manifest SHA-256만 표시한다. 패키지 전체 목록이나 무관한 호스트 설정은 싣지 않는다.

## 대시보드 구성

1. `01-fp32.html`: 기준판 품질·지연·자원, static QDQ와의 차이, 공통 실행 조건.
2. `02-static-qdq.html`: 양자화판 품질·지연·자원, FP32 대비 차이, 양자화 제한 사항.

두 페이지는 상단 탭으로 서로 이동할 수 있다. 각각 동일 비교 요약과 쌍별 표본 결과를 보여 주며, CSS 막대그래프로 Accuracy/Recall, 전체 지연, peak RSS, 모델 크기를 비교한다. 입력 수·결측·실패 여부와 CPU-only 또는 GPU 상태를 첫 화면에 표시하고, 외부 CDN 없이 열리게 만든다.

## 현재 제한

현재 실행 환경은 macOS ARM64 CPU이며 Docker 엔진은 Linux ARM64, CUDA GPU와 TensorFlow가 없다. 이 조건에서 기존 697개 표본 재실행은 장시간이 예상되어 사용자가 중단시켰다. YouTube의 다른 업로더 영상을 내려받아 처리하지 않는다. 입력 파일이 준비되면 위 조건에서 가능한 전체 Fusion 실행을 시도하고, GPU/서버가 없어서 얻지 못한 값은 빈 값으로 표시한다.
