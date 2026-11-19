# 원격 GPU 실행 연동 문제 정의

- 작성일: 2026-11-12
- 대상 독자: 백엔드·배포 담당자
- 목적: 로컬 Docker에서 실행 중인 Fusion API가 JupyterHub GPU 서버를 사용하지 못하는 현재 구조와 필요한 결정을 명확히 전달한다.

## 배경

- 저장소에는 비동기 Fusion API, SQLite 작업 큐, 단일 worker, Nginx 구성이 있다.
- 현재 Docker Desktop의 `merge-simpson` 프로젝트에서 `api`, `worker`, `nginx`가 실행 중이다. 이 Mac은 Apple M5 ARM64이며 NVIDIA GPU가 없으므로 현재 worker는 `FUSION_REQUIRE_CUDA=0`으로 CPU 실행 중이다.
- GPU Compose 설정의 `gpus: all`은 Docker가 실행되는 같은 호스트의 GPU를 worker에 연결한다. 원격 주소를 지정하거나 JupyterHub로 추론을 전달하는 설정은 아니다.
- 사용자가 제시한 `http://10.80.160.147:8888/`은 이 환경에서 HTTP 302로 `/hub/`에 응답했다. JupyterHub 웹 진입점이 reachable하다는 것만 확인했으며, 로그인 후 API·GPU·저장소 접근은 확인하지 않았다.
- 기존 worker는 컨테이너 안에서 체크포인트를 검증한 뒤 `python -m fusion.run`을 자식 프로세스로 실행한다. `torch.cuda.is_available()`도 그 컨테이너 환경에서 검사한다. JupyterHub API, 원격 job 제출, SSH 실행 기능은 구현되어 있지 않다.

## 문제 정의

백엔드가 영상 분석을 요청할 때 실제 R(2+1)D 추론은 로컬 Mac Docker가 아니라 `10.80.160.147:8888` 뒤의 GPU 서버에서 실행되어야 한다. 현재 API의 worker는 로컬 Docker 호스트에서만 분석하므로, 요청을 원격 Jupyter GPU에 전달하거나 원격 완료 결과를 회수할 수 없다. 현재 CPU 모드는 로컬 호스트 자원을 쓰며 원격 GPU를 사용하지 않는다.

## 목표 동작

1. 백엔드는 기존 API에 영상을 제출하고 작업 ID를 받는다.
2. 작업 실행은 인증된 원격 GPU 실행 환경에서 수행된다.
3. 백엔드는 기존 상태 조회와 결과 조회 계약을 그대로 사용한다.
4. 체크포인트·필요한 모델 캐시·작업 파일의 이동 또는 공유 방식을 정하고, 처리 결과가 기존 `shots/events/settings` 계약을 유지한다.

## 현재 확인된 한계

- `/hub/`가 응답한다는 사실만으로 JupyterHub가 REST job 실행 API를 제공하거나 외부 backend 호출을 허용한다고 볼 수 없다.
- Jupyter 노트북 UI에 수동으로 파일을 올려 셀을 실행하는 방법은 가능성이 있지만, 이는 현재 Docker API의 자동 비동기 worker 연동이 아니다.
- JupyterHub의 인증 방식/token, 사용자별 서버 경로, kernel 수명·재시작 정책, GPU 모델/할당량, 외부 모델 다운로드 허용, 업로드·결과 보관 정책이 미확정이다.
- 이전 기록에는 `10.80.160.148:8888`의 RTX 3090 환경이 등장하지만, 사용자가 제시한 현재 주소는 `.147`이므로 동일 서버·동일 하드웨어라고 가정하지 않는다.

## 해결 완료 기준

- 인증된 방식으로 `.147`의 실행 권한과 GPU 가용성을 확인한다 (`torch.cuda.is_available()`, 장치·VRAM, Python/PyTorch/CUDA 호환).
- 다음 실행 방식 중 하나를 확정하고 재현 가능한 연결을 만든다: (a) GPU 서버에 전용 worker/API를 배치하고 현재 API가 그 worker에 작업을 전달, 또는 (b) JupyterHub의 지원되는 서버 API를 사용해 원격 kernel 작업을 제출·회수.
- 기존 API의 업로드→queued/running/succeeded/failed→결과 조회 흐름이 원격 작업에서도 유지된다.
- 실제 영상 1개로 체크포인트 해시, GPU 실행, 결과 JSON을 검증하고 재시작·실패 상태를 확인한다.
- 로컬 Mac에서 `FUSION_REQUIRE_CUDA=0`으로 CPU fallback하지 않고, remote worker 실행 결과에 GPU 장치 사용이 기록된다.

## 백엔드 담당자에게 필요한 결정·정보

- `.147`의 JupyterHub가 자동화용 API/token 사용을 지원하는지, 아니면 GPU 서버 내부에 별도 worker/API를 설치해야 하는지.
- 영상 업로드 크기·보관 기간, 결과 회수 방식, 외부 backend가 사용할 접근 경로와 TLS/auth 책임자.
- GPU 서버로 전달할 체크포인트 및 코드 버전, Hugging Face/Whisper/YAMNet 모델 캐시·외부 다운로드 정책.

## 관련 구현

- 로컬 API/큐: `fusion/api.py`, `fusion/jobs.py`
- 로컬 worker 및 CUDA 검사: `fusion/worker.py`
- 로컬 Compose/GPU 호스트 연결: `compose.yaml`, `compose.gpu.yaml`
- API 계약과 배포 절차: `docs/handoff/261111-01-fusion-api-deployment-handoff.md`
