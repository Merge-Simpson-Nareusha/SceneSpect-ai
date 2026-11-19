# Fusion → BE 진행 보고·결과 전송 클라이언트

## 동작

1. 호출자가 `POST /v1/analyses`에 `video`와 선택 필드 `be_analysis_id`(BE가 발급한 ID, `[A-Za-z0-9_-]{1,64}`)를 보낸다.
2. worker가 작업을 시작하면 BE의 `PUT {FUSION_BE_BASE_URL}/analyses/{id}/fusion-progress`로 `running`을 보고하고, 5초마다 단계 변화(`scene_split` … `event_assembly`)를 보고한다.
3. 분석이 끝나면 `fusion.contract.to_service_contract` 결과(payload v1.0)를 `PUT .../fusion-result`로 전송하고, `completed` 또는 `failed`(+`error_code`)를 보고한다.
4. 전송 상태는 `GET /v1/analyses/{id}`의 `delivery_status`(`pending|delivered|failed|skipped`, 미사용이면 null)와 `delivery_error`로 확인한다.

## 설정과 규칙

| 항목 | 값 |
|---|---|
| `FUSION_BE_BASE_URL` | 예: `https://<BE-HOST>/api/v1`. 비어 있으면 전송하지 않고 `delivery_status=skipped` |
| `FUSION_BE_TIMEOUT_SECONDS` / `FUSION_BE_ATTEMPTS` | 기본 30초 / 결과 전송 5회(진행 보고는 2회) |
| 재시도 | 429·500·502·503·504·연결 오류만, 1→2→4초 백오프, `Retry-After` 존중. 그 외 4xx는 즉시 실패 |
| 인증 | 없음 |
| 진행 보고 실패 | 로그만 남기고 분석에 영향 없음 |
| 결과 전송 실패 | 작업은 `succeeded`로 유지(결과는 `GET /v1/analyses/{id}/result`로 조회 가능), `delivery_status=failed` |

명세: [`docs/plans/261111-02-fusion-result-storage-api.yaml`](../plans/261111-02-fusion-result-storage-api.yaml)(진행 보고 `fusion-progress` 추가).
코드: `fusion/be_client.py`, `fusion/worker.py`, `fusion/run.py --progress-file`.

## 아직 필요한 것

- BE 구현과 실제 호스트. 주소가 정해지면 `.env`에 `FUSION_BE_BASE_URL`만 넣고 worker를 재빌드·재시작하면 된다.
- 전송 실패 건 자동 재전송은 없다(필요하면 `delivery_status=failed` 건을 모아 재전송하는 기능을 추가).

## 로컬 모의 BE로 검증한 결과 (2026-11-18)

- 실제 BE가 없어 `tools/261118-01-mock-be-server.py`(127.0.0.1:9000)를 BE 대역으로 사용한다. 받은 요청은 `runs/mock-be/`에 저장된다.
- `.env`에 `FUSION_BE_BASE_URL=http://host.docker.internal:9000/api/v1`을 두면 Docker worker가 호스트의 모의 BE에 연결한다. BE 호스트가 정해지면 이 값만 바꾼다.
- 6초짜리 샘플 영상을 `be_analysis_id=ana_local_1`로 분석해 `running`(6단계 상태 변화) → `fusion-result` 201 → `completed` 보고와 `delivery_status=delivered`를 확인했다.

## analysis_id 연결 흐름

1. 사용자가 BE에서 영상 분석을 요청하면 **BE가 `analysis_id`를 먼저 발급**하고 분석 건을 만든다.
2. BE(또는 BE의 호출자)가 ML `POST /v1/analyses`에 영상과 `be_analysis_id=<그 ID>`를 함께 보낸다.
3. ML은 자체 job ID(`analysis_id`, 조회용)와 `be_analysis_id`를 함께 저장하고, BE로 보내는 모든 PUT 경로에 `be_analysis_id`를 쓴다.
