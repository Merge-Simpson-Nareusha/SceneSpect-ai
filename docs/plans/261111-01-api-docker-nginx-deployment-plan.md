# Fusion API Docker·Nginx 배포 계획

- 작성일: 2026-11-11
- 목적: 현재 CLI 형태인 `fusion.run`을 영상 분석 API로 제공하고, Docker·Nginx 구성과 배포자 인수인계를 완성한다.
- 배포 대상: `fusion/`, `shot_split/`, `r2plus1d_training/`, `speech/`, `audio_events/`의 영상 폭력 분석 파이프라인. 루트 이미지 탐지 API는 대상이 아니다.
- 현재 상태: `fusion/run.py`는 영상 경로와 R(2+1)D 체크포인트를 받아 JSON 파일을 만드는 CLI였다. HTTP API, SQLite 작업 큐/단일 worker, Docker Compose, Nginx와 배포 handoff를 추가했다. 서버 기동과 실제 GPU 분석은 배포 담당자의 환경에서 확인해야 한다.

## 1. 목표 형태

```text
Client → TLS ingress → Compose Nginx (loopback·요청 제한) → Fusion API
                                                           └→ 단일 GPU worker → fusion.run 로직
                                                                              └→ 영속 작업/모델 볼륨
```

- 첫 배포는 단일 GPU worker로 순차 처리한다. 현재 `fusion.run`은 GPU 추론과 Whisper·YAMNet을 함께 쓰므로, 다중 API worker가 같은 GPU에서 동시에 모델을 실행하도록 두지 않는다.
- 영상 분석은 요청이 오래 걸릴 수 있으므로 비동기 작업 방식으로 제공한다. 업로드 요청은 작업 ID를 반환하고, 별도 상태 및 결과 조회로 완료를 확인한다. Nginx가 수 분짜리 추론 요청을 계속 붙들고 있지 않게 한다.
- Docker Compose로 `api`, `worker`, `nginx`를 구성한다. API·worker 포트는 외부에 직접 공개하지 않고 Nginx만 공개한다. 영속 데이터는 제한된 작업 볼륨에 둔다.
- API는 `FUSION_API_KEY` Bearer 인증을 요구하고 문서 탐색 경로는 비활성화한다. 사용자별 권한 분리는 제공하지 않으므로 단일 신뢰된 호출자용 키로만 연결한다.

## 2. 먼저 고정할 API 계약

| 경로 | 동작 | 응답 기준 |
|---|---|---|
| `POST /v1/analyses` | `video` 파일을 업로드하고 분석 작업을 등록 | `202 Accepted`, `analysis_id`, `status`, 상태 조회 URL |
| `GET /v1/analyses/{id}` | 작업 상태 및 오류 요약 조회 | `queued`, `running`, `succeeded`, `failed` 중 하나 |
| `GET /v1/analyses/{id}/result` | 완료된 fusion JSON 조회 | 현재 `fusion.run`이 만드는 결과 스키마 유지 |
| `GET /health` | 프로세스 상태 확인 | 모델 추론 없이 가벼운 상태 응답 |

- 첫 버전은 현재 CLI 기본 설정만 노출한다. 임계값, `--no-gate`, YAMNet·Whisper 비활성화 옵션은 API 파라미터로 열지 않는다. 운영에서 필요성이 확인되면 별도 버전으로 검토한다.
- 작업 ID는 서버가 생성하며, 업로드 파일명은 경로로 사용하지 않는다. 결과 조회는 작업 소유자/인증 범위 안에서만 허용한다.
- 결과 JSON의 기존 `video` 필드에는 서버 절대 경로 대신 클라이언트 파일명 또는 작업 상대 식별자를 기록한다. 외부에 내부 경로가 노출되지 않도록 API 응답 계약에 맞춰 저장한다.
- SQLite 작업 장부와 작업 디렉터리를 영속 볼륨에 둔다. 컨테이너가 재시작되면 queued 작업은 재개하고, 중단된 running 작업은 실패 상태와 재시도 가능 안내로 복구한다. 하나의 worker만 같은 작업을 가져가도록 한다.

## 3. 저장소 변경 범위와 완료 조건

| 영역 | 작업 | 완료 기준 |
|---|---|---|
| `fusion/api.py`, `fusion/jobs.py`, `fusion/worker.py` | 기존 `fusion.run` 로직을 재사용하는 업로드·상태·결과 API, SQLite 상태 기록 및 단일 worker 추가 | 기존 분석 결과 계약을 유지하며 비동기 작업 조회 가능; 구문 및 Compose 설정 확인 |
| 업로드 경계 | 지원 형식, 파일 바이트(기본 2 GiB)·길이(기본 2시간)·큐(기본 20건) 제한, 경로 격리 | 잘못되거나 큰/긴 파일이 추론 전 거부되고 동시 제출에도 큐 상한 유지 |
| `requirements-fusion-api.txt` | 배포에 필요한 버전만 기존 fusion 환경에서 고정 | 패키지/모델 버전이 기준 숏 분할 환경과 일치 |
| `Dockerfile` | Python·PyTorch/CUDA 기반, FFmpeg, 비특권 사용자, 서비스 실행 명령 정의 | API·worker가 같은 이미지에서 재현 가능하게 기동 |
| `compose.yaml` | API·단일 worker·Nginx, GPU 할당, 내부 네트워크, 영속 볼륨 설정 | Compose 기동, worker는 하나, 공개 포트는 Nginx만 존재 |
| `deploy/nginx.conf` | multipart 크기 상한, 프록시 및 요청 제한 설정 | 업로드 제한·요청 라우팅 적용; TLS는 배포자의 외부 ingress에서 종료 |
| `docs/handoff/261111-01-fusion-api-deployment-handoff.md` | 하드웨어·도메인·모델·인증 설정, 실행·검증·원복 안내 | 배포 담당자가 스테이징 및 원복 절차를 재현 가능 |

기존 `requirements-gpu.txt`는 fusion 경로에 맞는 기준 의존성 목록으로 참고하되, API용 잠금 파일에는 실제 런타임 의존성만 반영한다. `pytest` 같은 개발 의존성은 운영 이미지에 넣지 않는다. Shot split 결과가 패키지 버전에 따라 달라질 수 있으므로 torch·transformers·opencv 버전은 임의 업그레이드하지 않는다.

## 4. 모델 및 런타임 전제

- R(2+1)D 체크포인트는 무시 대상 로컬 산출물 `gpu-bundle/multimodal-fusion/models/r2plus1d18/best_randomsplit.pt`에서 확인했으며, 크기 376,061,593 bytes, SHA-256 `6893832eb570a4cfd8fe1fdcc75fbe5f225baaeb9ee64d5bb1822f31a514fcdf`다. Git에는 넣지 않고 배포 서버의 읽기 전용 모델 볼륨으로 안전하게 전달한다. Worker 시작 시 체크섬을 확인한다.
- Shot split은 `openai/clip-vit-base-patch32`를 Transformers에서 불러온다. Whisper는 기본 `medium` 모델을 사용하고, YAMNet은 TensorFlow Hub에서 `https://tfhub.dev/google/yamnet/1` 모델을 불러온다. 인터넷 접근을 막는 운영 환경이면 필요한 파일을 사전에 캐시해 모델 캐시 볼륨에 제공해야 한다.
- 오디오 추출은 FFmpeg/ffprobe가 필요하다. 이미지에 둘 다 설치하고, 업로드한 컨테이너에 포함된 영상 코덱으로 샘플 입력을 확인한다.
- 현재 설정은 Torch CUDA 사용 가능 시 GPU를 택하고 Whisper는 기본 CPU/int8, TensorFlow는 CPU 전용이다. 배포 전 NVIDIA 런타임·드라이버·CUDA 호환성과 VRAM/RAM 여유를 서버에서 확인한다.
- Worker는 CUDA와 YAMNet 의존성이 없으면 시작을 거부한다. 분석 결과의 `settings.yamnet`과 `audio_track`으로 오디오 처리 여부를 확인한다.

## 5. 진행 단계

1. **구현 및 패키징 완료**: 업로드 API·작업 큐, 컨테이너, Nginx와 인수인계 문서를 준비했다. 기본 포트는 loopback 8080이며, 외부 서비스 전 TLS proxy와 운영 정책 설정이 필요하다.
2. **서버 환경 확정**: 배포 담당자가 GPU/드라이버/Container Toolkit, 외부 TLS·인증, 허용 업로드 크기·길이, 보관 기간을 채운다.
3. **모델/캐시 전달**: 체크포인트 해시 검증, HF·Whisper·YAMNet 캐시/외부 다운로드 정책을 적용한다.
4. **스테이징 검증**: 정상 오디오/무음 영상, 잘못된 파일, 크기 초과, 디코딩 오류, worker/API 재시작을 확인한다. 완료 JSON의 스키마·시간축·`settings.yamnet`·`audio_track`도 확인한다.
5. **운영 전환**: TLS와 접근 제한, 로그·보관·원복 절차가 준비된 뒤 배포 담당자가 운영에 반영한다.

## 6. 완료 기준 및 중단 조건

- 동일 체크포인트와 기준 환경에서 API 분석 결과가 CLI `fusion.run` 결과와 같은 결과 스키마와 설정값을 가진다. (서버 확인 대기)
- 작업 제출은 빠르게 ID를 반환하고 상태 조회가 queued → running → 완료/실패를 나타내며, worker 재기동 뒤 완료 결과가 유지된다.
- 서버에 GPU가 설정된 경우 worker가 의도한 CUDA 장치를 사용하고, 동시 제출에도 GPU 분석은 한 번에 한 작업만 수행한다.
- 영상 파일 검증, 요청 크기 제한, 작업별 파일 경로 격리, 결과 접근 제한, 로그의 민감 경로 제거가 확인된다.
- Nginx 경유로만 API를 접근할 수 있고, 인증/접근 제한과 TLS가 운영 전제에 맞게 작동한다.
- 아래 상황이면 스테이징 진행을 멈추고 담당자와 기준을 확정한다: 체크포인트를 확보하지 못함, 기준 패키지/CUDA 조합을 재현할 수 없음, YAMNet이 비활성화됨, 입력 영상 크기·보관 정책이나 인증 책임자가 정해지지 않음.

## 7. 범위 밖

- 루트 이미지 탐지 API의 Docker 배포 및 API 계약 통합.
- 현재 fusion의 임계값·분류 기준·모델 알고리즘 변경.
- 다중 GPU worker 확장, 분산 큐, 자동 오토스케일링.
- 루트 이미지 탐지 관련 파일 제거. 별도 정리 작업으로 분리한다.
