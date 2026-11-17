# Fusion 체크포인트 경로 조사

- 조사일: 2026-11-12
- 질문: Docker worker가 `/models/r2plus1d18/best_randomsplit.pt`를 찾지 못한 이유

## 결론

현재 작업 트리에는 체크포인트가 있다. 앞선 “체크포인트가 없다”는 판단은 `models/r2plus1d18/`만 확인하고 실제 Compose volume source를 확인하지 않아 생긴 경로 오판이다. 활성 Compose 설정은 로컬 GPU 번들의 `models` 디렉터리를 컨테이너 `/models`에 읽기 전용 마운트하며, 체크포인트 경로와 해시가 맞는다.

## 근거

| 확인 항목 | 결과 |
|---|---|
| 파일 위치 | `gpu-bundle/multimodal-fusion/models/r2plus1d18/best_randomsplit.pt` |
| 크기 | 376,061,593 bytes (약 359 MiB) |
| SHA-256 | `6893832eb570a4cfd8fe1fdcc75fbe5f225baaeb9ee64d5bb1822f31a514fcdf` |
| 컨테이너 내부 경로 | `/models/r2plus1d18/best_randomsplit.pt` |
| 활성 Compose 모델 볼륨 | 현재 설정에서 `gpu-bundle/multimodal-fusion/models:/models:ro` |
| Docker 안 마운트·해시 검사 | 파일 존재 및 기대 SHA-256 일치 |
| 실제 worker 초기화 검사 | 모델 디렉터리를 마운트하고 CUDA 요구를 끈 일회성 컨테이너에서 `Fusion worker ready: CUDA=False`와 기대 SHA-256 확인 |

## 왜 누락처럼 보였나

1. 배포용 Compose 기본값과 `.env.example`은 `FUSION_MODEL_DIR=./models`를 사용한다. 그 경로 아래에는 `.gitkeep`만 있고 체크포인트가 없다.
2. 현재 로컬 Compose 설정은 그 기본 경로 대신 `gpu-bundle/multimodal-fusion/models`를 실제 volume source로 사용한다. 이전 확인은 이 값을 출력하지 않아 마운트 상태를 놓쳤다.
3. 체크포인트 파일과 GPU 번들 전체는 `.gitignore`에서 무시되고, `.dockerignore`에서도 제외된다. 따라서 Git clone이나 Docker 이미지 빌드만으로 서버에 전달되지 않는다. 이는 저장소에 대용량 모델을 넣지 않고 별도 전달한다는 기존 정책과 일치한다.
4. `Fusion checkpoint not found` 로그는 모델 볼륨 없이 단독 `docker run`으로 worker를 실행했을 때 나온다. Compose의 모델 마운트가 빠진 검증 결과였고, 활성 Compose 구성에서 파일이 빠졌다는 뜻은 아니다.

## 배포 시 필요한 조치

원격 서버에는 이 로컬 전용 `gpu-bundle`이 자동 복제되지 않는다. 승인된 파일 전송으로 체크포인트를 서버의 `models/r2plus1d18/best_randomsplit.pt`에 두고 SHA-256을 확인하거나, 서버 경로에 맞게 `FUSION_MODEL_DIR`을 지정해야 한다. 체크포인트를 Git에 추가할 필요는 없다.

이번 조사는 경로·마운트·체크섬·worker 초기화까지만 확인했다. GPU 실추론은 Linux x86_64 NVIDIA 서버에서 별도로 검증해야 한다.
