# Fusion CPU worker end-to-end 스모크

실행일: 2026-11-17
목적: API에 제출한 영상이 Compose worker를 거쳐 음성·영상 Fusion 분석까지 완료되는지 확인.

## 실행 환경

- API, Nginx, worker Compose 서비스 모두 실행 중이며 API와 worker healthcheck 통과
- `FUSION_REQUIRE_CUDA=0`, worker 로그에서 `CUDA=False` 확인
- 체크포인트 SHA-256: `6893832eb570a4cfd8fe1fdcc75fbe5f225baaeb9ee64d5bb1822f31a514fcdf`
- 호스트: Apple M5 arm64. Compose의 API/worker 이미지는 `linux/amd64`로 설정되어 있어 이 CPU 실행 시간은 에뮬레이션 조건 포함
- 입력: `gpu-bundle/multimodal-fusion/samples/videos/requirements-gpu.mp4`, 3.8 MB, 약 16.65초

## 결과

- `POST /v1/analyses` 응답: `202 Accepted`, `queued`
- 작업 상태: `queued → running → succeeded`
- 처리 시간: 등록부터 완료까지 약 98초
- 결과: 숏 4개, 영상 점수화 성공 3개, 디코딩 실패 1개, 음향 패치 30개, 최종 이벤트 0개
- 결과 설정: `yamnet=true`, `audio_track=true`, `gate=visual_and_audio`, 영상 threshold 0.5, 음향 threshold 0.3
- 작업 ID: `9507ee46d1734a0391a3efbc10fd155a`

## 해석

Compose에 `worker` 서비스가 이미 지정되어 있었고, 실제 API 요청을 처리했다. worker는 모델이 아니라 대기열에서 분석 작업을 가져와 `fusion.run`을 실행하는 백그라운드 프로세스다. 이번에는 별도 worker 코드나 서비스를 추가할 필요가 없었다.

작업 상태 `succeeded`는 파이프라인이 결과 JSON까지 생성했다는 뜻이다. 영상 구간 1개가 디코딩되지 않았고 이벤트는 0개였으므로, 이 스모크는 동작 경로 확인이며 분류 품질 검증은 아니다. CPU 시간도 amd64 에뮬레이션이 포함되어 대상 Linux CPU의 성능 기준으로 사용할 수 없다.
