# 261110-02 Fusion 원시 출력과 서비스 인터페이스 대조

> 이 도식과 아래 원시 출력 열은 BE 계약 브랜치 통합 전 `--out` 구조를 기준으로 작성했다. 현재 브랜치에는 BE의 `fusion.contract` serializer와 `--contract-out`이 통합되어 있다. 서비스에는 `--out` 원시 JSON 대신 `--contract-out` 결과를 전달한다.

![fusion 파이프라인과 서비스 전달 스키마 간격](261110-02-current-runtime-architecture.png)

Mermaid 원본: [261110-02-current-runtime-architecture.mmd](261110-02-current-runtime-architecture.mmd)

## 원시 결과와 서비스 계약 대조

| 서비스 계약 필드 | 내부 `--out` 원시 JSON | `--contract-out` 서비스 JSON |
|---|---|---|
| `schema_version` | 없음 | `"1.0"` 생성 |
| 영상 파일명·길이 | 경로와 `duration_ms` 포함 | 의도적으로 제외 |
| `shots[].shot_id/start_ms/end_ms` | 생성 | 그대로 전달하고 표시용 시각 추가 |
| `events[].event_id` | 없음 | 시간순 ID 생성 |
| `events[].label` | `event_type` | `label`로 변환 |
| 이벤트 구간·표시 시각 | 정수 ms 구간 | 정수 ms와 `HH:MM:SS.mmm` 모두 생성 |
| 이벤트 점수·임계값·근거 상태 | 근거 필드와 설정에 기록 | 계약 필드로 매핑 |
| `events[].audio_events` | 오디오 패치 | 계약 항목 필드로 정리 |
| `events[].transcript` | `transcript_span` | `transcript`로 변환 |
| `events[].review_status` | 일부 결과에 포함 | 없으면 `pending` 생성 |

## 전달 경로와 게이트 차이

- 기본 `--out` 실행은 `--no-gate`가 없으면 보류 후보를 `suppressed_events`에 둡니다. 서비스 serializer는 `events`와 `suppressed_events`를 합쳐 계약의 `events`를 만듭니다.
- 서비스 JSON 생성에는 별도 `--contract-out` 경로를 사용합니다. 원시 `--out`은 내부 분석용이며, 서비스 계약에서 제외한 원본 미디어 정보도 포함합니다.
- 이 분리 덕분에 서비스 계약 결과에 `audio_not_run` 후보를 포함하는 데 `--no-gate`가 필요하지 않습니다. 4클립 probe의 사용자 정의 케이스 payload는 계속 원시 결과를 입력으로 사용합니다.
- `transcript_span`은 후보 이벤트의 숏에 연결된 전사입니다. 실제 전사 문자열은 모델 산출물이며 특정 문구를 보장하지 않습니다.
- `docs/reports/261103-02-fusion-output/api/payload.json`은 별도 API 예시입니다. 현재 서비스 계약은 `docs/plans/261110-06-fusion-domain-data-contract.md`와 schema 파일을 기준으로 합니다.

BE 계약 브랜치 통합 후 서비스 JSON을 생성하는 경로가 마련됐습니다. 백엔드 인터페이스에는 `--contract-out` 산출물을 사용하고, 내부 분석·probe 작업에는 `--out` 결과를 사용합니다.
