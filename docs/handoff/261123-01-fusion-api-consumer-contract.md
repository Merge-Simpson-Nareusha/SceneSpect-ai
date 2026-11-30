# Fusion API 소비자용 계약 (v1)

- 기준일: 2026-11-23
- 대상: `GET /v1/analyses/{id}/result` 응답과 업로드·상태 조회 API
- 기계 판독용 스키마: [`261123-01-fusion-result.schema.json`](261123-01-fusion-result.schema.json) (JSON Schema 2020-12)
- 도출 방식: **결과 샘플 1건을 고정한 것이 아니라 생성 코드에서 도출**했다. 샘플(`docs/reports/261118-0{3,4}-*/result.json` 3건)은 스키마 검증에만 썼고 모두 통과했다.

| 근거 코드 | 정하는 것 |
|---|---|
| `fusion/api.py` | 경로, 인증, 상태 코드, `video` 덮어쓰기 |
| `fusion/jobs.py`, `fusion/worker.py` | 상태 값, `error_code`, `worker_timing`, 필수 키 검증 |
| `fusion/run.py` | 최상위 키, `settings`, `performance` |
| `fusion/evidence.py` | `events` / `suppressed_events` 행과 `evidence_status` |
| `audio_events/yamnet.py` | `audio_patches` 라벨(5개 클래스) |

## 1. 엔드포인트

| 메서드·경로 | 인증 | 성공 | 오류 |
|---|---|---|---|
| `GET /health` | 없음 | 200 `{"status":"ok"}` | 503 |
| `GET /ready` | 없음 | 200 `{status, video_backend, video_model_sha256}` | 503 worker 미응답·모델 미검증 |
| `GET /v1/capabilities` | Bearer | 200 API/스키마 버전, backend, 모델 SHA-256, 업로드 제한, `callback_enabled` | 401 |
| `POST /v1/analyses` (multipart `video`, 선택 `external_id`: `[A-Za-z0-9._:-]{1,128}`) | Bearer | **202** 작업 객체 | 400 빈/읽을 수 없는 파일, 401, 413 크기·길이 초과, 415 확장자, 429 큐 가득 |
| `GET /v1/analyses/{id}` | Bearer | 200 작업 객체 | 401, 404 |
| `GET /v1/analyses/{id}/result` | Bearer | 200 결과 JSON | 401, 404, **409** 아직 `succeeded` 아님, 500 결과 파일 손상 |

인증: `Authorization: Bearer <FUSION_API_KEY>`. 오류 본문은 FastAPI 기본 `{"detail": "..."}`다.

### 작업 객체

| 필드 | 타입 | 설명 |
|---|---|---|
| `analysis_id` | string(hex 32) | 서버 생성 ID |
| `status` | `queued` \| `running` \| `succeeded` \| `failed` | |
| `filename` | string | 정제된 업로드 파일명 (`[A-Za-z0-9._-]`만) |
| `error_code` | string \| null | `failed`일 때만: `analysis_failed`, `analysis_timeout` |
| `created_at`, `updated_at` | string | UTC ISO-8601 (초 단위) |
| `status_url`, `result_url` | string | 상대 경로 |
| `external_id` | string \| null | 업로드 시 받은 BE 작업 ID |
| `callback_status` | `none` \| `pending` \| `delivered` \| `failed` | `none`=callback 미설정 |

### 결과 callback (push, 선택)

서버에 `FUSION_RESULT_CALLBACK_URL`(HTTPS 전용)과 `FUSION_RESULT_CALLBACK_TOKEN`이 설정된 경우에만 동작한다. 요청으로 URL을 받지 않는다. pull API는 그대로 유지된다.

- `POST <URL>`, `Authorization: Bearer <callback token>`, `Idempotency-Key: <analysis_id>`. 같은 작업이 재전송될 수 있으므로 BE는 멱등 처리해야 한다.
- 성공 본문: `{"schema_version":"1.0","event":"analysis.completed","analysis_id","external_id","status":"succeeded","result":<GET /result와 동일>}`
- 실패 본문: `"event":"analysis.failed"`, `"status":"failed"`, `error_code`만 포함(`result` 없음).
- 2xx = 수신 완료. 5xx·408·429·연결 오류·timeout은 30초부터 2배씩(최대 1시간) 최대 8회 재시도, 그 밖의 4xx·3xx(리다이렉트 미추적)는 `callback_status=failed`. callback 실패가 분석 `status`를 바꾸지 않으며 `/result`로 재조회할 수 있다.

호출 순서: 업로드 → `status`가 `succeeded`/`failed`가 될 때까지 폴링 → `/result`. 처리 시간은 실측 약 190~220초(30초 영상, CPU 4코어)이므로 폴링 간격은 5~10초를 권장한다. 완료·실패 작업은 기본 7일 후 삭제되어 404가 된다.

## 2. 결과 JSON 최상위

모든 키는 **항상 존재**한다(값이 비어 있으면 `[]`). 키 부재로 분기하지 말고 값으로 분기한다.

| 키 | 타입 | 설명 | 안정성 |
|---|---|---|---|
| `video` | string | 업로드한 파일명 (서버 경로가 아님) | 안정 |
| `duration_ms` | int | 영상 길이 | 안정 |
| `shots` | `[{shot_id,start_ms,end_ms}]` | 연속·비중첩 숏 구간. `shot_id`=`S0001`… | 안정 |
| `windows` | `[{shot_id,start_ms,end_ms,score,subclip_scores}]` | 숏별 영상 점수. `score`=서브클립 최댓값 | 안정 |
| `decode_failed_windows` | `[{shot_id,start_ms,end_ms,score:null}]` | 디코딩 실패 숏. `events` 판정에서 제외됨 | 안정 |
| `events` | Event[] | **제시 대상** 후보 (§3) | 안정 |
| `suppressed_events` | Event[] | 게이트에서 보류된 행 (§3) | 안정 |
| `speech_segments` | `[{shot_id,start_ms,end_ms,text}]` | Whisper 전사(ko), 원본 영상 시각 기준 | 안정 |
| `audio_patches` | Patch[] | YAMNet 패치 중 대상 5개 클래스 최상위 | 참고 |
| `audio_short_shots` | string[] | 0.96초 미만이라 음향 분석을 건너뛴 `shot_id` | 참고 |
| `settings` | object | 실행 조건 (§4) | 일부 안정 |
| `performance` | object | 단계별 시간(ms). 서버 내부 계측 | 참고 |
| `worker_timing` | object | worker 계측 | 참고 |

- 시간 단위는 전부 **밀리초 정수**, 원본 영상 시작 기준이다.
- 점수(`score`, `visual_score`)는 소수 실수이며 임계값 `settings.threshold`(기본 0.5)와 비교된다. 정확도·보정(calibration)은 검증된 값이 아니다. 임계값은 `run.py` 주석대로 **validation으로 정해진 값이 아니다**.
- **안정**: 키 이름·타입·의미를 `/v1`에서 바꾸지 않는다. **참고**: 내부 계측·진단용. 값 구조가 바뀔 수 있으니 화면·로직의 의존 대상으로 쓰지 않는다.

## 3. Event 행 (`events[]`, `suppressed_events[]`)

필드: `shot_id`, `start_ms`, `end_ms`, `event_type`, `rule_ids`(현재 항상 `[]`), `evidence_status`, `visual_score`(number \| **null**), `audio_events`(Patch[]), `transcript_span`(speech 행[]), `review_status`(항상 `"pending"`).

`evidence_status` 값과 위치 (API는 게이트가 항상 켜져 있다):

| 값 | `event_type` | `visual_score` | 의미 | 위치 |
|---|---|---|---|---|
| `audio_supported` | `physical_violence_candidate` | number | 영상 점수 ≥ threshold **그리고** 겹치는 YAMNet 패치(점수 ≥ `audio_threshold`) 있음 | `events` |
| `visual_only` | `physical_violence_candidate` | number | 영상만 임계값 이상 | `suppressed_events` |
| `audio_not_run` | `physical_violence_candidate` | number | 음향 분석 미실행 | `suppressed_events` |
| `audio_only_unverified` | `unverified_impact` | **null** | 영상 후보 없는 숏의 충격음. 후보로 승격하지 않고 기록만 | `suppressed_events` |

소비자가 알아야 할 결과:

1. **`events`에는 `audio_supported`만 온다.** 영상 단독 후보는 `suppressed_events`에 있으니 버리지 말고 "보류" 목록으로 다룬다.
2. **오디오 트랙이 없는 영상은 `events`가 항상 빈 배열**이다 (`settings.audio_track=false`, 후보는 전부 `audio_not_run`으로 보류). "폭력 없음"이 아니라 "음향 근거 없음"이다.
3. `events`가 비어 있어도 정상이다. `decode_failed_windows`가 비어 있지 않으면 일부 숏은 판정에서 빠진 것이다.
4. 이 결과는 **사람 검토용 후보**다 (`review_status=pending`). 폭력 여부의 확정 판정이 아니다.
5. 위협 발화(R-VERBAL)는 규칙을 수정 중이라 행을 만들지 않는다. 전사는 `transcript_span`에 붙기만 한다.

Patch: `{start_ms, end_ms, label, score}`. `label`은 `Shout`, `Yell`, `Screaming`, `Slap, smack`, `Slam` 중 하나다.

## 4. `settings`

| 키 | 값 | 안정성 |
|---|---|---|
| `analysis_unit`, `speech_unit` | 항상 `"shot"` | 안정 |
| `threshold` | number (기본 0.5) | 안정 |
| `audio_threshold` | number (기본 0.3, 임시값) | 안정 |
| `gate` | `"visual_and_audio"` (API 고정. `"none"`은 CLI 전용) | 안정 |
| `yamnet` | bool — 서버에 YAMNet 설치 여부 | 안정 |
| `audio_track` | bool — 입력에 오디오 트랙이 있는지 | 안정 |
| `audio_unit` | `"shot"` (API 고정) | 참고 |
| `video_meta` | `{fps, frame_count}` | 참고 |
| `sampling` | `{train_stride_sec, stride_frames, clip_len}` | 참고 |

API는 임계값·`--no-gate`·음성/음향 비활성화 옵션을 요청 파라미터로 열지 않는다(`261111-01-api-docker-nginx-deployment-plan.md` §2). 따라서 위 "API 고정" 값은 요청으로 바꿀 수 없다.

## 5. 버전·변경 규칙 (제안)

- **하위 호환 변경(키 추가, 새 `evidence_status` 값, 새 `label`)은 `/v1`에서 허용**한다. 소비자는 모르는 키·열거값을 무시하고 오류로 처리하지 않는다.
- **키 삭제·이름 변경·타입 변경·의미 변경은 `/v2`** 로만 한다.
- 스키마는 `additionalProperties`를 막지 않는다. 생성 코드를 바꾸면 이 문서와 스키마를 같은 커밋에서 갱신한다.

## 6. 알려진 불일치와 한계

- `docs/plans/261027-03-multimodal-fusion-flow/261027-03-model-flow.md` §5.2는 이 계약보다 오래되어 `suppressed_events` 등 키가 빠져 있다. **계약은 이 문서가 우선**한다.
- `docs/reports/261103-02-fusion-output/api/payload.json`(`schema_version: "1.0"`, `video` 객체)은 결과 사이트용 변환물이며 API 응답이 아니다.
- 응답 모델은 `fusion/schemas.py`(Pydantic)로 OpenAPI에 노출된다. 이 문서·JSON Schema와 같은 커밋에서 갱신한다. 미지의 키는 그대로 통과한다.
- 스키마 검증은 위 샘플 3건에서만 확인했다. 오디오 트랙이 없는 영상, 디코딩 실패 숏이 있는 영상은 실제 결과로 검증하지 못했고 코드 읽기로만 기술했다.
