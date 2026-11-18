# Fusion API Docker E2E 검증 결과

- 실행일: 2026-11-12
- 계획: `docs/plans/261112-01-fusion-api-e2e-validation-plan.md`
- 범위: 저장소 Docker 이미지의 API, SQLite 작업 큐, Nginx 경유 HTTP 계약
- 실행 환경: macOS arm64의 Docker Desktop, Linux/amd64 이미지 에뮬레이션

## 결과

| 검증 | 결과 | 확인 내용 |
|---|---|---|
| Compose 정적 설정 | 통과 | 배포 설정과 테스트 override의 병합 성공. 실제 GPU Compose 설정도 확인해 공개 포트가 `127.0.0.1:8080`인 Nginx 하나뿐이고 API 직접 포트는 없으며 worker는 1개임을 확인 |
| 이미지 빌드 | 통과 | 저장소 `Dockerfile`의 `fusion-api:local` 빌드 완료 |
| 서비스 기동 | 통과 | 실제 API 이미지와 Nginx, 테스트 worker 기동. API·worker healthcheck 통과 및 Nginx 경유 요청 성공 |
| Health / 인증 | 통과 | Nginx 경유 `/health` 200, 인증 없는 업로드 401 |
| 업로드 경계 | 통과 | 미지원 형식 415, 잘못된 영상 400, 설정한 바이트/길이 제한 초과 각각 413 |
| 큐 경계 | 통과 | 큐가 찬 상태의 추가 제출 429, 처리 중 결과 조회 409 |
| 정상 요청 흐름 | 통과 | 정상 영상 202 제출, `queued → running → succeeded`, 결과 200 및 `shots/events/settings` 계약 확인 |
| 경로 격리 | 통과 | `../client clip.mp4`를 `client_clip.mp4`로 정리하고 결과에서 내부 경로가 노출되지 않음 |
| 영속성 | 통과 | API·worker·Nginx 재기동 뒤 완료 상태와 결과 JSON 유지 |
| 없는 작업 | 통과 | 존재하지 않는 작업 ID 404 |

API E2E 항목은 모두 통과했다. 길이 제한은 테스트 환경에서 2초로 낮춰 검증했고, 업로드 크기 제한은 64 KiB로 낮춰 검증했다. 테스트 영상은 ffmpeg로 생성했다.

## 체크포인트 결정과 미검증 범위

- 계약 E2E에는 R(2+1)D 체크포인트가 필요하지 않다. 실제 배포 이미지의 API와 Nginx, ffprobe, SQLite 큐를 사용하고 분석 실행 단계만 fixture worker로 대체했다.
- 체크포인트는 로컬에 있다: `gpu-bundle/multimodal-fusion/models/r2plus1d18/best_randomsplit.pt`, 376,061,593 bytes, SHA-256 `6893832eb570a4cfd8fe1fdcc75fbe5f225baaeb9ee64d5bb1822f31a514fcdf`. 저장소의 `models/r2plus1d18/` 경로는 비어 있지만, 현재 Compose 설정은 GPU 번들의 `models` 디렉터리를 `/models`에 읽기 전용으로 마운트한다.
- 체크포인트 마운트 경로와 해시는 Docker 컨테이너 안에서 확인했다. 실제 worker도 이 디렉터리를 마운트하고 `FUSION_REQUIRE_CUDA=0`으로 시작시켜 `Fusion worker ready` 및 기대 해시를 확인했다. 이는 파일 접근·무결성·worker 초기화 확인이며 GPU 추론 확인은 아니다.
- 별도로 모델 볼륨 없이 단독 `docker run`한 worker는 `/models/...`에서 체크포인트를 찾지 못했다. 이 결과는 Compose의 마운트 설정을 반영하지 않은 실행에서 나온 것이므로 체크포인트 부재 증거로 보지 않는다.
- 실제 추론은 Linux x86_64 NVIDIA GPU 서버에서 NVIDIA Container Toolkit/CUDA, YAMNet 및 모델 캐시까지 확인해야 한다. 현재 Docker 호스트는 arm64이며 컨테이너 로그에 NVIDIA 드라이버가 없다고 표시되므로 GPU 추론과 결과 동등성은 미검증이다.
- 이 결과는 테스트 worker가 반환한 fixture JSON의 HTTP 전달을 확인한 것이며 분류 정확도, 실영상 처리, `settings.yamnet` 또는 실제 오디오 감지를 증명하지 않는다. 운영 배포 승인으로 해석하면 안 된다.

## 재현 명령

체크포인트와 NVIDIA 런타임을 준비한 Linux 서버에서 `docs/handoff/261111-01-fusion-api-deployment-handoff.md`의 기동 절차를 수행한 뒤, 실제 영상으로 제출·상태·결과 검증을 반복한다. 로컬 테스트는 `fusion-api-e2e-261112` 전용 Compose 프로젝트와 볼륨을 사용했으며 컨테이너·네트워크·볼륨은 실행 후 제거했다. 빌드된 `fusion-api:local` 이미지는 다음 로컬 확인을 위해 남겼다.
