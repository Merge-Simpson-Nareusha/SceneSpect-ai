# Static QDQ Fusion 배포 브랜치 안내

- 브랜치: `feature/#45-quantized-fusion-deploy`
- 기준 브랜치: `deploy` @ `c7ca698`
- 영상 모델: ONNX Runtime CPU static QDQ per-channel INT8
- 배포 방식: Docker Compose worker가 양자화 모델을 기본 실행

## 무엇이 바뀌었나

이 브랜치는 `deploy`의 전체 Fusion API와 작업 큐를 유지하면서 R(2+1)D 영상 점수 경로를 static QDQ 모델로 바꿉니다. 기존처럼 FP32 checkpoint를 worker 기본 모델로 쓰지 않습니다. 모델 파일이 없거나 지정한 SHA-256과 다르거나 ONNX Runtime에서 열 수 없으면 worker가 시작을 거부합니다. 자동으로 FP32로 돌아가는 경로는 없습니다.

양자화 대상은 R(2+1)D 영상 분류기입니다. CLIP 장면 분할, 영상 샘플링과 전처리, 16프레임 입력, softmax 점수와 숏 내 최댓값 결합, 폭력 점수 임계값 0.5, YAMNet·Whisper, 동일 숏의 영상·오디오 근거 결합, Fusion JSON 계약은 유지합니다. 결과 `settings.video_backend`에 `onnx-static-pc`가 표시됩니다.

## 모델 파일 준비

모델 가중치는 크기가 약 30 MiB라 Git에 넣지 않습니다. 저장소의 로컬 실험 산출물 `runs/quantization/r2plus1d/r2plus1d18-static-pc.onnx`를 배포 서버 프로젝트의 `models/r2plus1d18-static-pc.onnx`로 안전하게 전달합니다. 현재 산출물의 기대 SHA-256은 다음과 같습니다.

```text
07b4bc8ebff1932c8cff31069f214dc3d4f1da75b77539b0b93c42fc06438328
```

배포 서버에서 확인합니다.

```sh
mkdir -p models
sha256sum models/r2plus1d18-static-pc.onnx
cp .env.example .env
```

`.env`의 `FUSION_VIDEO_ONNX_SHA256`은 실제 파일의 SHA-256과 같아야 합니다. 다른 모델 파일을 선택하면 해시도 바꾸고 그 모델의 평가·출처를 별도로 기록해야 합니다. 배포 시 GPU 번들이 제공하던 FP32 checkpoint는 더 이상 영상 점수 경로에 필요하지 않습니다.

## 실행

NVIDIA GPU를 쓰는 기존 서비스 구성으로 기동합니다. 영상 INT8 모델은 CPU ONNX Runtime에서 실행하고, 나머지 Fusion 모듈은 기존 CUDA 설정을 따릅니다.

```sh
docker compose -f compose.yaml -f compose.gpu.yaml config
docker compose -f compose.yaml -f compose.gpu.yaml build
docker compose -f compose.yaml -f compose.gpu.yaml up -d
docker compose -f compose.yaml -f compose.gpu.yaml logs --tail=100 worker
```

로그에서 `video_backend=onnx-static-pc`와 모델 해시가 포함된 `Fusion worker ready`를 확인합니다. API 경로, 인증, 큐, 결과 조회는 기존 [Fusion API 배포 인수인계](261111-01-fusion-api-deployment-handoff.md)의 절차를 따르되, 모델 준비와 해시 설정은 이 문서를 우선합니다.

CLI 단독 실행도 기본으로 같은 ONNX 경로를 사용합니다.

```sh
python -m fusion.run VIDEO --out out.json --video-onnx models/r2plus1d18-static-pc.onnx
```

개발 비교에 Torch FP32를 명시할 경우에만 `--video-backend torch --ckpt PATH`를 사용합니다. Compose worker는 항상 static QDQ 경로를 지정합니다.

## 품질과 배포 판단

static QDQ는 모든 평가 자료에서 무하락을 보장하지 않습니다. AIRTLab+VID 697개에서 Accuracy는 ONNX FP32 74.75%에서 74.61%로 0.14 percentage point 낮았고, VID 단독은 81.99%에서 81.61%였습니다. 공식 RWF validation에서는 두 모델 모두 85.75%였습니다. FP32 점수 기준 판정 뒤집힘은 AIRTLab+VID에서 3/697 (0.43%)이었습니다. 이 결과는 threshold 0.5 및 고정된 전처리로 얻은 별도 양자화 평가 자료이며, 제품 정확도 보증을 뜻하지 않습니다.

따라서 이 브랜치는 사용자가 정확도 소폭 하락을 허용하는 효율 후보 코드입니다. 과거 모델 크기·실행 시간 수치는 단회 탐색 결과이므로 서비스 속도 개선을 보장하지 않습니다. 제품 적용 전 실제 Linux x86 서버의 배포 구성과 입력으로 정확도·폭력 Recall, 처리 시간, 메모리를 반복 확인해야 합니다.
