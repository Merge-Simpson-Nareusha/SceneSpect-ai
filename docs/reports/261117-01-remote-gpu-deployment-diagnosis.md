# 원격 GPU 서버 배포 진단

- 확인일: 2026-11-17
- 대상: `10.80.160.147` JupyterHub 계정 `teammergedgsw`
- 결론: 현재 계정/서버 상태로는 이 저장소의 Docker 배포가 불가능하고, JupyterHub 프록시를 통한 외부 조회도 확인되지 않는다.

## 확인한 증거

| 항목 | 확인 결과 |
|---|---|
| Docker 소켓 | `/var/run/docker.sock` 권한은 `root:docker`, `0660`이며 사용자 `teammergedgsw`는 `docker` 그룹에 포함되지 않음. `docker info`가 permission denied로 실패. |
| 관리자 권한 | `sudo` 실행 파일이 없음. 계정에서 그룹 변경이나 시스템 패키지 설치를 할 수 없음. |
| GPU | NVIDIA 드라이버 `535.230.02`, RTX 3090 4개가 보임. 기존 사용자 venv는 Python 3.8.10, PyTorch `1.9.0+cu111`. |
| 현재 앱 소스 | Jupyter 사용자 홈에서 Fusion API 프로젝트 파일과 체크포인트를 확인하지 못함. |
| 사용자 공간 대안 | `ffmpeg`, `ffprobe`가 없고 Jupyter Server Proxy 경로도 HTTP 404. 직접 `10.80.160.147:8080` 접속은 timeout. |
| SSH | 배치 모드 SSH 접속이 host key verification에서 중단됨. 호스트 키 검증을 우회하지 않음. |
| 로컬 Mac Compose | `api`, `worker`는 healthy이고 Nginx는 `127.0.0.1:8080`에만 바인딩됨. 이는 GPU 서버 배포나 다른 컴퓨터의 접속 가능성을 의미하지 않음. |

## 판단과 다음 조치

가장 짧은 경로는 서버 관리자가 Docker 소켓 접근을 승인된 배포 계정에 제공하거나 Compose 배포를 대신 수행하는 것이다. Docker 그룹 추가는 호스트 관리자 권한이 필요하며 일반 계정에서는 해결할 수 없다. 배포 후 외부 접속은 서버의 네트워크/리버스 프록시 설정과 정확한 주소·포트가 별도로 필요하다.

업로드 편의를 위해 `deploy/261117-01-fusion-gpu-server-bundle.tar.gz`를 만들었다. 42개 항목에 API 소스와 체크포인트를 포함하며, `.env`와 데이터셋은 넣지 않았다. 크기는 345,514,165 bytes이고 압축 안 체크포인트 SHA-256은 기대값과 일치한다. 아직 GPU 서버로 전송하지 않았다.

Compose의 Nginx 호스트 바인딩을 `FUSION_BIND_ADDRESS`로 설정 가능하게 했다. 기본값은 `127.0.0.1`을 유지한다. 허용된 내부망에서 직접 열 때 배포 `.env`에 `FUSION_BIND_ADDRESS=0.0.0.0`을 지정하면 의도 주소는 `http://10.80.160.147:8080/docs`가 된다. 현재 이 URL은 timeout이며, 주소가 실제로 열렸다는 뜻은 아니다.

Dockerfile의 CUDA 12.6.3 전체 스택은 드라이버 560.35.05가 기준이다. 다만 관측된 535.230.02 드라이버에 맞추는 사용자 공간 후보로 PyTorch 2.5.1/torchvision 0.20.1 CUDA 12.1, Transformers 4.57.2/tokenizers 0.22.1, TensorFlow CPU 2.21.0 조합을 준비했다. CUDA 12.1의 기준 드라이버는 530.30.02다. 이 후보는 PyTorch GPU 스모크 및 영상 분석으로 검증되기 전까지 동작 보장으로 간주하지 않는다.

사용자 공간 실행도 현재는 막혀 있다. 프로젝트 소스와 체크포인트가 없고, Fusion은 시스템 `ffmpeg`/`ffprobe`를 직접 호출하는데 둘 다 없다. 이번 재확인에서는 `.147:8888`이 HTTP 302로 응답해 JupyterHub 웹 서버까지는 연결됨을 확인했다. `/user/teammergedgsw/proxy/8000/docs`는 HTTP 404, `.147:8080/docs`는 timeout이라 API 전달 경로는 열려 있지 않다. 준비 스크립트 `tools/261117-01-fusion-jupyter-env.sh`는 사용자가 업로드한 프로젝트 루트에서 실행할 수 있도록 구성했지만, 원격에서 실행하지 않았다.

## 하지 않은 작업

- 서버에 코드/체크포인트 전송, Docker 실행, Python 패키지 설치를 하지 않았다.
- 서버 포트를 열거나 JupyterHub 설정을 바꾸지 않았다.
- 현재 확인된 네트워크 경로가 없어, 서버 주소로 Swagger를 제공한다고 확인하지 않았다.

## 호환성 참고 자료

- [NVIDIA CUDA 12.2 release notes](https://docs.nvidia.com/cuda/archive/12.2.2/cuda-toolkit-release-notes/index.html): CUDA 12.1/12.2의 Linux 드라이버 기준
- [PyTorch previous versions](https://pytorch.org/get-started/previous-versions/): PyTorch 2.5.1 + torchvision 0.20.1 CUDA 12.1 설치 조합
- [Transformers 4.57.2 package metadata](https://pypi.org/project/transformers/4.57.2/)
- [TensorFlow build compatibility table](https://www.tensorflow.org/install/source): TensorFlow Python/CUDA 호환성 참고
