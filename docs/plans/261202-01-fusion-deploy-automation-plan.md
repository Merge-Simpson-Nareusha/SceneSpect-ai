# Fusion 로컬 CPU/ngrok 배포 자동화 구현 계획

> **For agentic workers:** 구현 단계는 현재 세션에서 순서대로 수행한다.

**Goal:** 현재 체크아웃의 Fusion 실행 파일을 로컬 CPU Compose에 배포하고, health와 Swagger 확인 후 ngrok URL을 출력한다.

**Architecture:** `deploy/fusion-deploy.sh`가 현재 저장소의 Compose 스택을 CPU 모드로 빌드·기동한다. 기존 `.env`와 Compose 볼륨을 보존하고, health·Swagger 확인 뒤 ngrok Agent API에서 해당 포트의 터널만 재생성해 HTTPS 주소를 출력한다.

**Tech Stack:** Bash, Docker Compose, ngrok Agent API, Python standard library

**Spec:** `docs/handoff/261202-01-fusion-deploy.md`

## Global Constraints

- Docker Compose에서 `FUSION_REQUIRE_CUDA=0`을 설정한다.
- 로컬 `.env`와 Compose 데이터 볼륨을 보존한다. API 키는 출력하지 않는다.
- ngrok은 `127.0.0.1`에 바인딩한 Fusion Nginx 포트만 터널링한다.
- 기존 ngrok에서는 Fusion 포트 터널만 닫고 다시 연다. 다른 upstream 터널은 유지한다.
- `docker compose down -v` 또는 데이터 볼륨 삭제를 하지 않는다.
- 현재 체크아웃에서 Fusion runtime에 필요한 파일만 복사한다.

## Review Focus

- 로컬 `.env` 누락·API 키 공백·공개 bind 주소 설정은 Compose 실행 전에 실패해야 한다.
- worker readiness 실패는 ngrok 터널 갱신 전에 실패해야 한다.
- 기존 ngrok의 다른 upstream 터널은 유지해야 한다.
- 기존 Fusion 포트 터널은 교체 후 새 URL 확인까지 수행해야 한다.
- 체크포인트 누락, Compose health 실패, 외부 Swagger 실패는 성공 URL 출력 전에 실패해야 한다.

## Task 1: 로컬 CPU/ngrok 배포 진입점

**Files:** `deploy/fusion-deploy.sh`, `deploy/fusion-deploy.env.example`, `.gitignore`

- [x] 로컬 `.env`를 확인하고 CPU 모드로 Compose를 빌드·기동한다.
- [x] `/ready`, worker health, `CUDA=False`, `/docs`를 확인한다.
- [x] ngrok Agent API에서 Fusion 포트 tunnel만 재생성하고 다른 upstream은 유지한다.
- [x] 반환된 HTTPS Swagger 주소를 호출해 HTTP 성공을 확인한다.

## Task 2: 반복 사용 절차와 agent 연결

**Files:** `docs/handoff/261202-01-fusion-deploy.md`, `workflow/261016-01-agent-workflow-plugin/skills/fusion-deploy/SKILL.md`, plugin README/package

- [x] 로컬 `.env` 1회 준비와 이후의 단일 배포 명령을 설명한다.
- [x] Fusion 배포 요청의 agent 절차를 스크립트 호출 하나로 연결한다.
- [x] Plugin 패키지의 목록과 버전을 함께 갱신한다.

**Verification:** 별도 테스트 요청이 없어 자동화 테스트는 만들거나 실행하지 않는다. 결과 보고에는 실행하지 않은 검증을 명시한다.
