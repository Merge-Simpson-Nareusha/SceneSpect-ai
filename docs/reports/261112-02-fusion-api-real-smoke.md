# Fusion API 실제 영상 스모크 테스트

- 실행일: 2026-11-12
- 입력 영상: `data/1103test-folder/requirements-gpu.mp4`
- 실행 형태: 실제 Docker Compose API → Nginx → 실제 worker → `fusion.run`

## 입력과 모델

| 항목 | 값 |
|---|---|
| 영상 | 3,947,501 bytes, H.264 956×720, AAC 오디오, 16.672초 |
| 영상 SHA-256 | `6692d1c03f06cc211b13eb1d01b28e9bd604cd4350350dcb6519904fb9679fa1` |
| 이미지 | `fusion-api:local`, `linux/amd64`, 14.5 GB |
| 체크포인트 | `gpu-bundle/multimodal-fusion/models/r2plus1d18/best_randomsplit.pt` |
| 체크포인트 SHA-256 | `6893832eb570a4cfd8fe1fdcc75fbe5f225baaeb9ee64d5bb1822f31a514fcdf` |
| 실행 장치 | Apple M5 ARM64 Docker Desktop에서 amd64 에뮬레이션, CUDA 사용 불가; 검증용으로만 `FUSION_REQUIRE_CUDA=0` 적용 |

## 결과

- Nginx/API/worker health 200, 영상 제출 202, 상태 `queued → running → succeeded`, 결과 조회 200.
- 실제 worker가 체크포인트를 읽고 R(2+1)D, CLIP 숏 분할, Whisper, YAMNet 경로를 실행했다. 결과 설정은 `audio_track=true`, `yamnet=true`, `gate=visual_and_audio`였다.
- 결과: 4개 shot 중 3개 구간 점수화, 1개 디코딩 실패(`S0004`, 6,970–16,653 ms), 최종 events 0개. 작업은 성공 상태지만 이 입력은 일부 시각 구간이 점수화되지 않았다. 이벤트 0개는 이 한 영상의 파이프라인 결과이며 분류 성능 검증이 아니다.
- JSON 산출물은 로컬 전용 `runs/261112-01-fusion-smoke/result.json`에 남겼다. 입력 영상·체크포인트는 읽기 전용으로 마운트했다.

## 발견 및 변경

첫 직접 실행은 Whisper 모델을 새로 받는 중 `/app/speech/work`에 쓸 권한이 없어 실패했다. `speech/config.py`의 Whisper 다운로드 경로가 이미지의 root 소유 코드 디렉터리 아래로 고정되어 있었기 때문이다. `compose.yaml`에서 기존 영속 `model-cache` 볼륨을 `/app/speech/work`에도 연결해 해결했고, 배포 인수인계 문서에 캐시 경로를 반영했다. 수정한 Compose를 사용한 실제 API/worker 분석은 완료됐다.

## Docker 상태 스냅샷

테스트 종료 후 기준:

- Docker Engine 29.9.3, Docker Desktop `aarch64`.
- `fusion-api:local` 이미지(ID `92ac359e83df`, 14.5 GB)와 `nginx:1.28-alpine`(92.5 MB) 보유.
- Fusion API/worker/Nginx 컨테이너는 실행 중이 아니다. 스모크용 컨테이너와 임시 `job-data` 볼륨은 삭제했다.
- 다른 실행 컨테이너는 `mysql80` 하나(3307→3306). coc-bot, draft-idea-bot, webtoon-motion 컨테이너는 중지 상태.
- 원래의 `merge-simpson_job-data` 볼륨은 보존했고, 모델 다운로드가 저장된 `merge-simpson_model-cache`는 2.6 GB다.

GPU Compose overlay와 기본 CUDA 필수 worker는 이 Apple 호스트에서 실행하지 않았다. 운영용 GPU 동작·속도 및 분류 품질은 Linux x86_64 NVIDIA 서버에서 별도 확인해야 한다.
