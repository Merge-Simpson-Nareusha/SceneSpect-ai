# GPU 서버 Fusion API 배포 후속 요청서

- 작성일: 2026-11-17
- 목적: 이 문서 하나로 서버 관리자 또는 후속 코딩 에이전트가 Fusion API 배포와 원격 Swagger 검증을 이어가게 한다.
- 목표: GPU 서버에서 모델 worker와 API를 실행하고, 같은 내부망/VPN의 다른 컴퓨터에서 Swagger를 열어 백엔드팀에 전달한다.

## 복사해서 전달할 요청

안녕하세요. 백엔드팀 연동을 위해 Fusion API와 Swagger를 GPU 서버에 배포하려고 합니다. 현재 로컬 Mac에서는 API와 Swagger가 동작하지만 GPU 서버에는 배포되지 않았습니다. 준비된 코드·모델 묶음과 아래 현황을 확인해 서버 주소, GPU 실행 환경, 포트 경로를 맞춰 주실 수 있을까요?

과거 관리자 안내에는 GPU 서버 주소가 `10.80.160.148`이라고 정정되어 있습니다. 두 주소 모두 JupyterHub 응답이 관측됐으므로 실제 GPU 서버인지 `hostname -I`와 `nvidia-smi`로 먼저 확인 부탁드립니다. 서버가 확인되면 다음 중 가능한 방식으로 부탁드립니다.

1. 관리자 계정으로 프로젝트를 배포해 주시거나, 정책상 허용되는 경우 `teammergedgsw` 계정의 Docker 권한을 부여하고 JupyterHub 사용자 서버를 재시작해 주세요.
2. 현재 서버 드라이버와 Dockerfile의 CUDA 12.6.3 구성이 호환되는지 확인해 주세요. 관측된 `.147`의 드라이버는 `535.230.02`였고, `.148`의 드라이버는 아직 확인되지 않았습니다. 호환되지 않으면 드라이버 업데이트 또는 사용자 공간 CUDA 12.1 실행 경로를 결정해 주세요.
3. 아래 서버 묶음을 서버 홈에 복사하거나 업로드할 수 있게 해 주세요. 묶음은 약 330 MiB입니다. JupyterHub 앞단에서 예전 `413 Request Entity Too Large` 문제가 기록되어 있으므로, 직접 복사하거나 앞단 업로드 제한을 512 MiB 이상으로 조정해 주세요.
4. 다른 내부망/VPN 컴퓨터에서 접속하도록 Nginx를 `0.0.0.0:8080`에 바인딩하고 TCP 8080 경로를 허용해 주세요. 외부 주소는 서버 확인 후 결정하고, 접속 테스트 주소는 `http://<GPU-SERVER-IP>:8080/docs`입니다. 직접 포트가 어렵다면 Jupyter Server Proxy 설치·활성화를 검토해 주세요.
5. 완료 후 서버 내부 `/health`, Nginx 경유 `/docs`, worker의 CUDA 상태와 체크포인트 해시를 확인해 결과를 알려 주세요.

Docker 권한을 사용자에게 부여할 수 없는 경우, 관리자 측에서 배포해 주셔도 괜찮습니다. Docker 그룹은 root 수준 권한을 주므로 관리자 승인 없이 사용자 계정에 추가하지 말아 주세요.

## 현재 확인된 사실

| 항목 | 상태 |
|---|---|
| 로컬 API | Compose의 `api`, `worker` healthy; 로컬 Swagger HTTP 200 확인 |
| 로컬 호스트 포트 | Nginx가 `127.0.0.1:8080`에만 바인딩됨. GPU 서버 배포 상태가 아님 |
| `.147:8888` | JupyterHub 1.4.2가 `/hub/`로 HTTP 302 응답 |
| `.148:8888` | JupyterHub 1.4.2가 `/hub/`로 HTTP 302 응답. 과거 관리자 메시지는 `.148`을 올바른 주소로 정정 |
| `.147:8080/docs` | timeout |
| `.148:8080/docs` | 연결 거부. 현재 해당 포트에서 API가 응답하지 않음 |
| `.147` Docker | 사용자 `teammergedgsw`는 `docker` 그룹에 없고 `sudo` 없음. 소켓은 `root:docker`, `0660`; 사용자 `docker info`는 permission denied |
| `.147` GPU | RTX 3090 4개, 드라이버 `535.230.02`. `.148`과 같은 서버라고 가정하지 말고 재확인 필요 |
| Jupyter 프록시 | `/user/teammergedgsw/proxy/8000/docs`는 404. `/hub/user-redirect/proxy/8000/docs`는 미인증 상태에서 로그인 경로로 리다이렉트; 로그인 후 동작은 미확인 |
| SSH | 사용자는 SSH 접속이 안 될 것으로 안내함. 과거 시도도 host key verification에서 멈췄으며 검증을 우회하지 않음 |
| API 설정 | `FUSION_API_KEY`가 없으면 API가 시작되지 않음. 비밀값은 `.env`에만 저장하고 문서/채팅에 넣지 않음 |

## 준비된 파일

- 서버 묶음: `deploy/261117-01-fusion-gpu-server-bundle.tar.gz`
  - API·모델 코드와 체크포인트 포함, `.env`와 데이터셋 제외
  - 체크포인트 SHA-256: `6893832eb570a4cfd8fe1fdcc75fbe5f225baaeb9ee64d5bb1822f31a514fcdf`
- 사용자 공간 환경 스크립트: `tools/261117-01-fusion-jupyter-env.sh`
  - 관측된 535 드라이버에 맞춘 CUDA 12.1 PyTorch 조합을 준비
  - 사전 조건으로 소스, GPU, Python 3.10 설치 가능성, 시스템 `ffmpeg`/`ffprobe`가 필요
- 외부 바인딩 설정: `compose.yaml`의 `FUSION_BIND_ADDRESS`
  - 기본값은 `127.0.0.1`; 직접 내부망 접속 시 `.env`에 `0.0.0.0`을 지정

## 실행 절차

### 1. 실제 GPU 서버 확인

JupyterHub에 로그인해 Terminal에서 실행한다. 이 결과로 `.147` 또는 `.148` 중 배포 대상을 확정한다.

```bash
hostname -I
nvidia-smi --query-gpu=name,driver_version --format=csv
id
stat -c '%A %U:%G %n' /var/run/docker.sock
docker info
```

### 2. 관리자 권한 적용 및 반영

관리자가 사용자에게 Docker 권한을 승인한 경우에만 GPU 서버 관리자 쉘에서 실행한다.

```bash
sudo usermod -aG docker teammergedgsw
getent group docker
id teammergedgsw
```

그 다음 사용자는 JupyterHub Control Panel에서 본인 서버를 Stop/Start한다. 재시작 후 Terminal에서 확인한다.

```bash
id -nG
docker info
```

### 3. 묶음 업로드·압축 해제

JupyterHub 파일 업로드를 사용하려면 앞단 업로드 한도가 330 MiB보다 커야 한다. 한도를 바꾸기 어렵다면 관리자가 파일을 사용자 홈으로 직접 복사한다.

```bash
mkdir -p ~/fusion-api
tar -xzf ~/261117-01-fusion-gpu-server-bundle.tar.gz \
  -C ~/fusion-api --strip-components=1
cd ~/fusion-api
printf '%s  %s\n' \
  6893832eb570a4cfd8fe1fdcc75fbe5f225baaeb9ee64d5bb1822f31a514fcdf \
  models/r2plus1d18/best_randomsplit.pt | sha256sum -c
```

체크포인트 검증 결과가 `OK`여야 한다.

### 4. Docker 배포 경로

먼저 `nvidia-smi`에서 실제 GPU 서버 드라이버를 확인한다. 현재 Dockerfile은 `nvidia/cuda:12.6.3-cudnn-runtime-ubuntu22.04`를 사용한다. 보수적인 전체 호환 기준으로 드라이버 `560.35.05` 미만이면 Docker 기동을 진행하지 말고 관리자에게 드라이버 업데이트 또는 대체 실행 경로를 요청한다.

확인 후 `.env`를 만들고 API 키를 생성한다. 키는 터미널에 출력되지 않는다.

```bash
cp .env.example .env
python3 - <<'PY'
from pathlib import Path
import secrets

p = Path('.env')
text = p.read_text()
text = text.replace('FUSION_API_KEY=\n', f'FUSION_API_KEY={secrets.token_hex(32)}\n', 1)
text = text.replace('FUSION_BIND_ADDRESS=127.0.0.1\n', 'FUSION_BIND_ADDRESS=0.0.0.0\n', 1)
p.write_text(text)
p.chmod(0o600)
PY
```

관리자가 TCP 8080을 허용한 뒤 기동한다.

```bash
docker compose -f compose.yaml -f compose.gpu.yaml config
docker compose -f compose.yaml -f compose.gpu.yaml up -d --build
docker compose -f compose.yaml -f compose.gpu.yaml ps
curl -fsS http://127.0.0.1:8080/health
```

다른 컴퓨터에서 확인한다.

```bash
curl -I http://<GPU-SERVER-IP>:8080/docs
curl -fsS http://<GPU-SERVER-IP>:8080/openapi.json
```

`<GPU-SERVER-IP>`는 1단계에서 확인한 주소로 바꾼다. `10.x.x.x`는 사설 주소이므로 접속 컴퓨터도 같은 내부망 또는 VPN에 연결되어야 한다. 분석 API 호출에는 생성된 API 키가 필요하다.

### 5. 드라이버 업데이트가 어려운 경우

`.147`에서 관측한 드라이버 `535.230.02`는 사용자 공간 CUDA 12.1 후보(스크립트 기준 최소 `530.30.02`)에는 맞지만, 실제 `.148` 환경은 별도 확인이 필요하다. 이 경로는 Docker 권한을 피할 수 있으나 관리자에게 시스템 `ffmpeg`/`ffprobe` 설치와 Jupyter Server Proxy 활성화를 요청해야 한다. 이후 프로젝트 루트에서 실행한다.

```bash
INSTALL_OK=1 bash tools/261117-01-fusion-jupyter-env.sh
```

이 스크립트는 의존성 환경만 준비하며 API/worker 기동, 프로세스 감독, 외부 포트 개방까지 하지는 않는다. 이를 운영 API로 간주하지 말고, JupyterHub 로그인 후 프록시 URL로 접근하는 임시 경로로만 사용한다. Jupyter 프록시가 준비되면 URL은 보통 다음 형태다.

```text
http://<GPU-SERVER-IP>:8888/hub/user-redirect/proxy/8000/docs
```

## 완료 판정

- 실제 서버 IP와 해당 서버 GPU/드라이버를 확인함.
- 서버에서 코드와 체크포인트가 배포되고 체크포인트 해시가 일치함.
- API와 worker가 실행되고 worker 로그에 `CUDA=True` 및 기대 해시가 표시됨.
- 서버 내부 `/health`가 `{"status":"ok"}`를 반환함.
- 다른 컴퓨터에서 동일 내부망/VPN을 통해 `/docs` HTTP 200과 `/openapi.json`을 확인함.
- Swagger에서 API 키 설정 후 요청 계약을 확인하고, 백엔드팀에 실제 주소를 전달함.

## 작업 제한과 사용자 할 일

- 사용자는 다른 컴퓨터에서 접속 가능한 API 주소를 요청했다. 주소 후보는 `.148`이지만 관리자 정정 메시지만으로 확정하지 말고 1단계에서 검증한다.
- 서버에 포트를 실제 개방하기 전 사용자가 원하는 대상망/주소를 확인한다. 기본 loopback 설정을 임의로 바꾸어 실행하지 않는다.
- SSH host key 검증을 끄지 않는다. Docker 권한·방화벽·JupyterHub 설정이 필요하면 관리자에게 요청한다.
- Flow 과거 대화에 GPU 계정 비밀번호가 평문으로 노출된 기록이 있다. 값은 재사용·문서화하지 말고 교체를 권고한다.
- 사용자 할 일: JupyterHub에 로그인해 실제 서버 주소/GPU 정보를 확인하고, 묶음을 업로드하거나 관리자에게 홈 디렉터리로 복사해 달라고 요청한다. Docker 그룹이 반영되면 본인 JupyterHub 서버를 재시작한다.

## 참고 자료

- [Docker Linux 사후 설정](https://docs.docker.com/engine/install/linux-postinstall/): Docker 그룹 권한 및 로그인 세션 갱신
- [NVIDIA CUDA 릴리스 노트](https://docs.nvidia.com/cuda/archive/12.8.0/cuda-toolkit-release-notes/index.html): CUDA 12.6 드라이버 요구사항 표
- [PyTorch 이전 버전 설치 조합](https://pytorch.org/get-started/previous-versions/): 사용자 공간 CUDA 12.1 후보
- [Jupyter Server Proxy 포트 경로](https://jupyter-server-proxy.readthedocs.io/en/latest/arbitrary-ports-hosts.html)
- [IANA 사설 IPv4 주소](https://www.iana.org/help/private-addresses)
