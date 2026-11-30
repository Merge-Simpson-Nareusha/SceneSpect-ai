# Static QDQ R(2+1)D-18 모델 구조

## 변경 범위

양자화는 Fusion 안의 **영상 분류기**에만 적용한다. CLIP 장면 분할, 프레임 샘플링·전처리, YAMNet·Whisper, 이벤트 결합과 API 결과 계약은 기존 경로를 유지한다. 배포 설정과 BE 연동 방법은 [배포 인수인계 문서](../handoff/261130-01-quantized-fusion-deployment.md)를 따른다.

## 추론 구조

```mermaid
flowchart LR
  A[RGB 영상 프레임] --> B[숏 단위 16프레임 샘플]
  B --> C[128×171 resize · 112×112 center crop · 정규화]
  C --> D[R(2+1)D-18 ONNX]
  D --> E[2 logits: non_violent · violent]
  E --> F[softmax의 violent 점수]
  F --> G[숏 안 서브클립 점수 중 최댓값]
```

모델 입력은 `[1, 3, 16, 112, 112]` float32 텐서다. RGB 값을 0–1로 바꾸고 Kinetics mean/std로 정규화한다. R(2+1)D-18은 시공간 합성곱을 공간 합성곱과 시간 합성곱으로 나눈 잔차 네트워크다. 마지막 분류 헤드는 두 클래스 출력에 맞춘다. 클래스 순서는 `non_violent`, `violent`다.

각 영상 숏의 점수는 포함된 16프레임 서브클립들의 `violent` softmax 점수 중 최댓값이다. 기존 기준값 0.5와 이벤트 결합 규칙은 유지된다.

## 양자화와 실행

```mermaid
flowchart LR
  A[Torch FP32 체크포인트] --> B[ONNX opset 17 내보내기]
  B --> C[정적 MinMax 보정]
  C --> D[QDQ ONNX: QInt8 채널별 가중치 · QUInt8 활성값]
  D --> E[ONNX Runtime CPUExecutionProvider]
```

QDQ 그래프는 양자화·역양자화 노드로 정수 표현과 연산 경계를 명시한다. 배포 worker는 이 ONNX 모델을 기본 사용하며, 모델 누락·SHA-256 불일치·로드 실패 시 시작을 중단한다. FP32로 자동 전환하지 않는다. ONNX 가중치 파일은 Git에 포함하지 않고 서버에 별도 배치한다.

## 근거 코드

- `r2plus1d_training/model.py`: R(2+1)D-18과 2클래스 헤드
- `r2plus1d_training/video.py`: 프레임 입력 전처리
- `fusion/visual.py`: ONNX 추론과 숏 점수 결합
- `fusion/worker.py`: 모델 파일·해시 검증 및 CPU provider 선택
