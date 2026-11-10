# 261110-06 fusion 서비스 전달 데이터의 도메인 구조

![서비스 백엔드가 다룰 fusion 도메인 정보](261110-06-fusion-domain-data-contract.png)

Mermaid 원본: [261110-06-fusion-domain-data-contract.mmd](261110-06-fusion-domain-data-contract.mmd)

## 내용 항목

| 도메인 항목 | 계약 필드 | 백엔드에서의 의미 |
|---|---|---|
| 분석 결과 버전 | `schema_version` | 수신 데이터 해석 규칙의 버전. 예시 계약은 `1.0`. |
| 장면 구간 | `shots[].shot_id`, `start_ms`, `end_ms` | 분석 대상 타임라인을 나누는 구간. 모든 시각은 정수 ms. |
| 표시용 시각 | `start_time`, `end_time` | 화면 표시용 `HH:MM:SS.mmm`. 계산 기준은 항상 ms 필드. |
| 이벤트 식별·관계 | `events[].event_id`, `shot_id` | 검토·수정·이력에서 이벤트를 식별하고 부모 샷과 연결. 이벤트 구간은 해당 샷 안에 있어야 함. |
| 탐지 분류 | `events[].label` | 이벤트의 도메인 유형. 예: `physical_violence_candidate`; 음향 단독 이벤트는 `unverified_impact`로 구분 가능. |
| 이벤트 구간 | `start_ms`, `end_ms`, `start_time`, `end_time` | 후보가 걸친 타임라인 구간. `end_ms > start_ms`를 유지. |
| 점수와 판정 근거 상태 | `visual_score`, `threshold`, `evidence_status` | 영상 후보는 영상 임계값, `unverified_impact`는 오디오 임계값을 기록. `visual_score`는 보정된 확률을 뜻하지 않음. |
| 음향 증거 | `audio_events[]` | 보조 음향 클래스·점수·시간 구간. 실행되지 않았거나 해당 근거가 없으면 빈 배열. |
| 발화 증거 | `transcript[]` | 전사 구간의 시각과 텍스트. 텍스트는 모델 산출물이며 사람 검수 전 값. |
| 검토 수명주기 | `review_status` | 사람의 검토 진행 상태. 최초 산출은 `pending`. |
| 분석 설정(선택) | `settings` | 분석 단위, 임계값, YAMNet 사용 가능 여부·오디오 단위 등 결과 해석에 필요한 설정. 실제 근거 실행 여부는 이벤트의 `evidence_status`에 기록. 영상 원본 메타데이터는 제외. 모델 이름은 실행 코드가 실제 이름을 제공하지 않아 생략. |

## 시간과 관계 규칙

- `start_ms`와 `end_ms`가 시간의 기준값이고, 시간 문자열은 표시를 위해 이 값에서 계산합니다.
- `event.shot_id`는 `shots[].shot_id`를 참조합니다. 이벤트 구간은 해당 샷 구간 안에 있어야 합니다.
- 전사·음향 증거의 시각도 분석 타임라인 기준으로 통일합니다. 전사는 상위 이벤트에 샷 ID가 있으므로 중복 ID를 생략할 수 있습니다.
- `visual_score`는 모델 점수입니다. 현재 검증 상태로 폭력 확률이나 확정 판정으로 취급하면 안 됩니다. `review_status=pending`을 함께 전달합니다.
- 계약에는 영상 파일명·영상 ID·영상 전체 길이 등 원본 미디어 식별·메타데이터를 포함하지 않습니다. 이 범위는 이번 승인 계약에서 제외합니다.
- 이벤트 ID는 payload 안에서 시간순으로 부여합니다. 실행마다 독립적인 ID이므로 여러 분석 결과를 저장할 때는 백엔드가 결과 ID와 결합해야 합니다.
- 기본 gate가 보류한 후보도 `events`에 포함하고, `evidence_status`로 근거 상태를 구분합니다. `unverified_impact`도 별도 분류 이벤트로 전달합니다.
- 영상 후보의 `threshold`는 `settings.threshold`, `unverified_impact`의 `threshold`는 `settings.audio_threshold`입니다.

## 현재 코드에서 계약까지 필요한 변환

`fusion.run`의 내부 산출물은 기존 `--out` 형식을 유지합니다. `--contract-out`을 지정하면 `fusion.contract`가 `schema_version`, `event_id`, `label`, 표시용 시각, 이벤트별 임계값을 구성하고 `transcript_span`을 `transcript`로 변환해 별도 JSON으로 저장합니다. 변환 결과에는 `video`, `duration_ms`, `video_meta`, `audio_track`, 파일 경로가 들어가지 않습니다. YAMNet 사용 가능 여부는 `yamnet_available`로 전달하고 실제 근거 실행 상태는 `evidence_status`로 구분합니다. `events`와 `suppressed_events`의 후보를 합쳐 서비스 계약의 `events`로 전달합니다.
