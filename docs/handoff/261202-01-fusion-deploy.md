# Fusion 로컬 CPU 반복 배포

Fusion API와 worker를 현재 체크아웃에서 빌드해 이 Mac의 Docker Compose에 배포한다. GPU 서버·SSH 접근 진단은 이 절차의 선행조건이 아니다.

## 한 번만 준비

저장소 루트의 `.env`에 `FUSION_API_KEY`를 설정한다. `FUSION_BIND_ADDRESS=127.0.0.1`을 유지하고 Docker Desktop을 실행한다. API 키는 Git이나 채팅에 복사하지 않는다.

## 매번 배포

```bash
bash deploy/fusion-deploy.sh
```

스크립트는 `FUSION_REQUIRE_CUDA=0`으로 `merge-simpson` Compose 프로젝트를 재생성한다. API 주소가 바뀐 뒤 Nginx가 이전 upstream IP를 붙잡는 문제를 막기 위해 Nginx도 함께 재생성한다. `/health`, `/ready`, healthy worker, `CUDA=False`, Swagger를 확인한다. 그 다음 ngrok Agent API에서 Fusion 포트에 연결된 기존 터널만 닫고 다시 열어 새 HTTPS Swagger 주소를 확인한다. 같은 ngrok agent의 다른 터널은 유지한다.

Docker API를 사용할 수 없으면 로컬 Docker Desktop 권한 문제로 중단한다. GPU 서버의 SSH·Docker 진단은 별도 후속 작업이며, 이번 로컬 배포 경로로 대체되지 않는다.

## 실행 범위

배포는 현재 checkout의 Fusion 소스와 체크포인트를 사용한다. `.env`, 분석 데이터, Docker 볼륨, 다른 Compose 프로젝트를 삭제하거나 원격 서버로 전송하지 않는다.
