# Fusion API 배포 인수인계

- 기준일: 2026-11-11
- 코드: `fusion.api` HTTP API, `fusion.worker` 단일 GPU worker, NVIDIA CUDA runtime Docker image, Docker Compose + Nginx
- 대상: Linux x86_64 NVIDIA GPU 서버. 이전 Jupyter 기록의 서버는 root와 Docker가 없었으므로 이 배포 대상이라고 가정하지 않는다.
- 현재 저장소에서 Docker 배포까지 완료된 상태는 아니다. 배포 담당자는 아래 서버별 준비 후 스테이징 실행을 수행한다.

## 1. 필요한 모델 파일

R(2+1)D 체크포인트를 Git에 넣지 않는다. 기존 로컬 GPU 번들에서 안전한 파일 전송 경로로 배포 서버에 복사한다.

| 항목 | 값 |
|---|---|
| 로컬 파일 | `gpu-bundle/multimodal-fusion/models/r2plus1d18/best_randomsplit.pt` |
| 서버 위치 | `models/r2plus1d18/best_randomsplit.pt` (프로젝트 루트 기준) |
| 크기 | 376,061,593 bytes (약 359 MiB) |
| SHA-256 | `6893832eb570a4cfd8fe1fdcc75fbe5f225baaeb9ee64d5bb1822f31a514fcdf` |

컨테이너는 시작할 때 SHA-256을 비교하고 값이 다르면 worker를 시작하지 않는다. 파일을 의도적으로 교체한다면 `FUSION_CHECKPOINT_SHA256`을 함께 갱신하고 모델 검토를 별도로 한다.

## 2. 서버 준비

1. Linux x86_64, NVIDIA GPU와 호스트 드라이버, Docker Engine/Compose, NVIDIA Container Toolkit을 확인한다. Worker는 기본으로 CUDA를 필수로 요구한다.
2. `models/r2plus1d18/`에 체크포인트를 복사하고 SHA-256을 확인한다.
3. 프로젝트 루트에 `.env`를 만들고 API 키를 저장한다. 키를 Git이나 채팅에 넣지 않는다.

```dotenv
FUSION_API_KEY=<서버에서 openssl rand -hex 32 로 생성한 비밀값>
FUSION_HTTP_PORT=8080
FUSION_MAX_UPLOAD_BYTES=2147483648
FUSION_MAX_VIDEO_SECONDS=7200
FUSION_MAX_PENDING=20
FUSION_JOB_TIMEOUT_SECONDS=21600
FUSION_MODEL_DIR=./models
WHISPER_DEVICE=cpu
WHISPER_COMPUTE_TYPE=int8
```

4. 외부 TLS reverse proxy/Nginx를 준비해 `127.0.0.1:8080`으로 연결한다. 기본 Compose는 `FUSION_BIND_ADDRESS=127.0.0.1`로 loopback에만 바인딩한다. 허용된 내부망에서 직접 조회해야 하는 경우 `.env`의 `FUSION_BIND_ADDRESS`를 `0.0.0.0`으로 설정하고 호스트 방화벽에서 선택한 포트를 허용한다. 외부 공개는 TLS와 API 키 인증을 유지한다.
5. 첫 분석 때 Hugging Face(CLIP/Whisper)와 TensorFlow Hub(YAMNet) 모델 캐시 다운로드가 발생하므로 worker의 outbound 접근을 허용하거나 해당 모델 캐시를 사전 채운다.

## 3. 기동과 점검

```sh
docker compose -f compose.yaml -f compose.gpu.yaml config
docker compose -f compose.yaml -f compose.gpu.yaml build
docker compose -f compose.yaml -f compose.gpu.yaml up -d
docker compose -f compose.yaml -f compose.gpu.yaml ps
docker compose -f compose.yaml -f compose.gpu.yaml logs --tail=100 worker
```

Worker 로그에 CUDA 사용 가능, 기대 체크포인트 해시와 `Fusion worker ready`가 보여야 한다. Nginx 경유 health 확인:

```sh
curl -fsS http://127.0.0.1:8080/health
```

승인된 스테이징 파일 경로로 비동기 분석 확인:

```bash
read -rsp 'API key: ' FUSION_API_KEY; echo
VIDEO_PATH=/path/to/approved-staging-video.mp4
curl -fsS -H "Authorization: Bearer $FUSION_API_KEY" \
  -F "video=@${VIDEO_PATH}" \
  http://127.0.0.1:8080/v1/analyses
ANALYSIS_ID="paste-analysis-id-from-response"
curl -fsS -H "Authorization: Bearer $FUSION_API_KEY" "http://127.0.0.1:8080/v1/analyses/${ANALYSIS_ID}"
curl -fsS -H "Authorization: Bearer $FUSION_API_KEY" "http://127.0.0.1:8080/v1/analyses/${ANALYSIS_ID}/result" -o result.json
unset FUSION_API_KEY VIDEO_PATH
```

제출 응답의 `analysis_id`로 상태를 조회하고 `status=succeeded`가 되면 같은 ID의 `/result`를 조회한다. 결과에 `shots`, `events`, `settings`가 있고 `settings.yamnet=true`, 오디오 트랙이 있는 입력이면 `settings.audio_track=true`인지 확인한다. 오류 원인은 job 디렉터리의 `worker.log`에서 확인하며 API 응답에는 내부 예외와 서버 경로가 노출되지 않는다.

## 4. 운영 주의와 원복

- 큐는 단일 worker, SQLite WAL 작업 장부, 영속 `job-data` 볼륨을 사용한다. Worker 동시 복제 수를 1로 유지한다.
- 업로드/중간 WAV/Whisper 산출물/결과는 `job-data` 볼륨에 저장한다. 완료·실패 작업은 기본 7일 보존 후 worker가 파일과 DB 행을 정리하며, `FUSION_RETENTION_DAYS`로 기간을 조정할 수 있다. 대기·실행 중 작업은 정리 대상이 아니다.
- 모델 캐시는 별도 `model-cache` 볼륨에 저장된다. 이 볼륨은 Hugging Face/TensorFlow Hub 캐시(`/cache`)와 faster-whisper의 다운로드 경로(`/app/speech/work`)에 함께 연결된다. CUDA, 체크포인트 해시 또는 YAMNet이 준비되지 않으면 worker는 시작을 거부한다.
- API 키가 노출되면 서버 `.env`에서 키를 교체하고 컨테이너를 재기동한다.
- 롤백은 이전 코드 버전으로 이미지를 다시 빌드/기동한다. `job-data`, `model-cache`, 모델 체크포인트 볼륨은 삭제하지 않는다.
- 체크포인트는 기존 랜덤 split 학습 산출물이다. 이 배포는 파이프라인 동작을 제공하며, 모델 임계값·정확도의 새 성능 검증을 의미하지 않는다.

## 5. 현재 확인되지 않은 서버 조건

- 배포 서버 주소/접근 방식과 담당자.
- NVIDIA 드라이버/Container Toolkit이 GPU를 컨테이너에 노출하는지 여부.
- TLS 종료 위치, 외부 인증 정책, 허용 업로드 크기/영상 길이, 결과 보관 기간.
- 모델 저장소에서 HF/TF Hub 외부 다운로드를 허용하는지 여부.
