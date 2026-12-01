# ngrok AI 서버 Fusion API·worker 배포

- 작성일: 2026-12-01
- 목표: Linux NVIDIA AI 서버에서 기존 Fusion API와 단일 GPU worker를 Compose로 실행하고, ngrok HTTPS 주소로 API를 제공한다.
- 배포 묶음: `deploy/261201-01-fusion-ngrok-server-bundle.tar.gz`
- 포함: API/worker 소스, Docker/Compose 설정, Nginx 설정, R(2+1)D 체크포인트
- 제외: `.env`, API 키, 데이터셋, 작업 데이터, 모델 캐시

## 서버 준비

서버에는 Linux x86_64, NVIDIA GPU/드라이버, Docker Engine과 Compose plugin, NVIDIA Container Toolkit, ngrok 인증이 필요하다. 현재 Dockerfile은 CUDA 12.6.3 런타임을 사용한다. 실제 드라이버·GPU를 먼저 확인하고, Compose에서 GPU가 컨테이너에 보이는지 확인한다.

```bash
nvidia-smi
docker compose version
docker run --rm --gpus all nvidia/cuda:12.6.3-base-ubuntu22.04 nvidia-smi
```

## 압축 해제와 비밀값 설정

번들을 서버에 복사한 다음 실행한다.

```bash
mkdir -p ~/fusion-ai
tar -xzf 261201-01-fusion-ngrok-server-bundle.tar.gz -C ~/fusion-ai
cd ~/fusion-ai
cp .env.example .env
python3 - <<'PY'
from pathlib import Path
import secrets

p = Path('.env')
s = p.read_text()
s = s.replace('FUSION_API_KEY=\n', f'FUSION_API_KEY={secrets.token_hex(32)}\n', 1)
p.write_text(s)
p.chmod(0o600)
PY
```

`.env.example`의 기본 bind는 `127.0.0.1`이다. ngrok이 같은 서버에서 8080 포트로 연결하므로 공개 인터페이스에 직접 포트를 열 필요가 없다. API 키를 채팅이나 저장소에 복사하지 않는다.

## API와 worker 실행

```bash
docker compose -f compose.yaml -f compose.gpu.yaml config
docker compose -f compose.yaml -f compose.gpu.yaml up -d --build
docker compose -f compose.yaml -f compose.gpu.yaml ps
docker compose -f compose.yaml -f compose.gpu.yaml logs --tail=100 worker
curl -fsS http://127.0.0.1:8080/health
curl -fsS http://127.0.0.1:8080/ready
```

Worker 로그에서 `Fusion worker ready: CUDA=True`와 체크포인트 SHA-256 `6893832eb570a4cfd8fe1fdcc75fbe5f225baaeb9ee64d5bb1822f31a514fcdf`를 확인한다. `/ready`가 성공하기 전에는 ngrok을 API에 연결하지 않는다.

## ngrok 연결

8080 포트가 이미 다른 서비스로 터널링 중이면 먼저 기존 ngrok 설정의 upstream이 8080인지 확인한다. 별도 터널을 만들 수 있는 경우 AI 서버에서 실행한다.

```bash
ngrok http 8080
```

ngrok이 출력한 HTTPS 주소에 `/docs`를 붙여 Swagger를 확인한다. 외부 요청은 `Authorization: Bearer <서버의 FUSION_API_KEY>` 헤더를 사용한다. ngrok 주소는 임시 도메인일 수 있으므로 BE 설정에는 서버에서 실제 출력된 주소를 넣는다.

## 중지와 데이터

```bash
docker compose -f compose.yaml -f compose.gpu.yaml down
```

`down -v`는 사용하지 않는다. 분석 이력과 캐시가 있는 Compose volume을 삭제할 수 있다. 작업 데이터는 기본 7일 보존된다.

## 준비 상태와 한계

- 체크포인트 파일은 로컬 `gpu-bundle`의 모델과 일치하는 SHA-256으로 확인했다.
- 이 문서와 묶음은 서버 배포를 위한 준비물이다. AI 서버에서 실행하거나 ngrok 연결을 확인한 것은 아니다.
- 서버 드라이버, NVIDIA Container Toolkit, ngrok의 현재 upstream 및 공개 HTTPS URL은 해당 서버에서 확인해야 한다.
