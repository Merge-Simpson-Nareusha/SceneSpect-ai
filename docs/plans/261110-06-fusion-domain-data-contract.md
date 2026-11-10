# Fusion 서비스 전달 Payload 계약 v1.0

> **대상:** 서비스 백엔드·프론트엔드 통합 담당자
>
> **상태:** Fusion 코드의 `--contract-out` 출력 기준
>
> **범위:** 분석 결과, 샷, 이벤트, 근거 및 검토 상태

이 문서는 Fusion 분석 결과를 서비스가 저장·조회·검토할 때 사용할 JSON payload 계약을 정의합니다. 영상 원본 파일을 식별하거나 설명하는 정보는 payload에서 제외합니다. API 전송이나 백엔드 구현은 이 저장소의 범위가 아닙니다.

## 도메인 구조

![서비스 백엔드가 다룰 fusion 도메인 정보](261110-06-fusion-domain-data-contract.png)

Mermaid 원본: [261110-06-fusion-domain-data-contract.mmd](261110-06-fusion-domain-data-contract.mmd)

## 예시 payload

아래는 필드와 시간 형식을 보여주는 예시입니다. 실제 이벤트 값과 개수는 Fusion 분석 결과에 따라 달라집니다.

실제 저장 결과에서 변환한 payload는 [실제 GPU smoke payload](../reports/261110-09-fusion-service-payload-actual.json)를 참조하세요. 아래 예시 값과 실제 산출값은 구분합니다.

실제 payload 파일은 저장된 2026-11-03 GPU smoke 원시 결과를 현재 serializer로 변환한 스냅샷입니다. 원시 결과에 없던 값은 보충하지 않았으므로 당시 설정에 없던 `audio_unit`, `audio_threshold`는 생략되어 있습니다. 이벤트 ID와 표시용 시각은 현재 serializer가 실제 원시 결과에서 생성했습니다.

```json
{
  "schema_version": "1.0",
  "shots": [
    {
      "shot_id": "S0001",
      "start_ms": 0,
      "end_ms": 972,
      "start_time": "00:00:00.000",
      "end_time": "00:00:00.972"
    },
    {
      "shot_id": "S0002",
      "start_ms": 972,
      "end_ms": 5428,
      "start_time": "00:00:00.972",
      "end_time": "00:00:05.428"
    }
  ],
  "events": [
    {
      "event_id": "E0001",
      "shot_id": "S0002",
      "label": "physical_violence_candidate",
      "start_ms": 972,
      "end_ms": 5428,
      "start_time": "00:00:00.972",
      "end_time": "00:00:05.428",
      "visual_score": 1.0,
      "threshold": 0.5,
      "evidence_status": "audio_not_run",
      "audio_events": [],
      "transcript": [
        {
          "start_ms": 1462,
          "end_ms": 2742,
          "text": "어 시발"
        }
      ],
      "review_status": "pending"
    }
  ],
  "settings": {
    "analysis_unit": "shot",
    "speech_unit": "shot",
    "threshold": 0.5,
    "yamnet_available": false,
    "audio_unit": "shot",
    "audio_threshold": 0.3
  }
}
```

## 필드 정의

| 경로 | 형식 | 의미와 규칙 |
|---|---|---|
| `schema_version` | string | payload 해석 규칙의 버전. 현재 `1.0`. |
| `shots[]` | array | 분석 타임라인을 나누는 샷 목록. |
| `shots[].shot_id` | string | payload 안에서 샷을 식별하는 ID. 이벤트가 참조합니다. |
| `shots[].start_ms`, `end_ms` | integer | 샷 구간. `end_ms > start_ms`; 정수 ms가 기준 시간입니다. |
| `shots[].start_time`, `end_time` | string | `HH:MM:SS.mmm` 표시용 시간. ms에서 계산한 파생값입니다. |
| `events[]` | array | 검토할 탐지 후보와 근거·상태. 기본 gate에서 보류된 후보도 포함합니다. |
| `events[].event_id` | string | 시간순으로 부여하는 payload 내부 ID (`E0001`부터). 재분석 간 전역 고유 ID는 아닙니다. |
| `events[].shot_id` | string | `shots[].shot_id` 참조. 이벤트 구간은 참조한 샷 안에 있어야 합니다. |
| `events[].label` | string | 탐지 분류. 현재 코드 값은 `physical_violence_candidate`, `unverified_impact`. |
| `events[].start_ms`, `end_ms` | integer | 후보 구간. 정수 ms가 기준이며 `end_ms > start_ms`여야 합니다. |
| `events[].start_time`, `end_time` | string | 이벤트 표시용 시간. ms에서 계산합니다. |
| `events[].visual_score` | number \| null | 영상 모델 점수. 보정된 폭력 확률이나 확정 판정이 아닙니다. 음향 단독 후보는 `null`입니다. |
| `events[].threshold` | number \| null | 해당 분류에 적용한 임계값. 영상 후보는 `settings.threshold`, `unverified_impact`는 `settings.audio_threshold`. |
| `events[].evidence_status` | string | 근거 상태. 현재 코드 값은 `audio_not_run`, `audio_supported`, `visual_only`, `audio_only_unverified`. |
| `events[].audio_events[]` | array | 음향 근거. 각 항목은 `label`, `start_ms`, `end_ms`, `score`를 포함합니다. 근거가 없으면 빈 배열입니다. |
| `events[].transcript[]` | array | 전사 근거. 각 항목은 `start_ms`, `end_ms`, `text`를 포함합니다. 전사 텍스트는 사람 검수 전 모델 산출물입니다. |
| `events[].review_status` | string | 검토 상태. 초기값은 `pending`. |
| `settings` | object | 결과 해석에 필요한 선택적 실행 설정. 현재 CLI 출력에는 아래 설정 항목이 포함됩니다. |
| `settings.analysis_unit`, `speech_unit` | string | 영상 분석·전사 단위. 현재 `shot`. |
| `settings.threshold`, `audio_threshold` | number | 영상·음향 후보 생성 임계값. 이벤트별 `threshold` 의미는 위 규칙을 따릅니다. |
| `settings.yamnet_available` | boolean | 실행 환경에서 YAMNet을 사용할 수 있었는지 여부. 개별 이벤트의 실행 여부는 `evidence_status`로 확인합니다. |
| `settings.audio_unit` | string | 음향 분석 단위. 현재 CLI 값은 `shot` 또는 `whole`. |

## 백엔드 처리 규칙

- 모든 시간은 분석 타임라인의 정수 ms를 기준으로 저장합니다. `start_time`과 `end_time`은 표시용 파생값입니다.
- `event_id`와 `shot_id`는 한 payload 안에서만 식별자로 사용합니다. 여러 분석 결과를 저장할 때는 백엔드의 분석 결과 ID와 함께 묶어야 합니다.
- `visual_score`만으로 자동 확정 판정을 내리지 않습니다. 초기 `review_status`는 `pending`입니다.
- gate가 `events`에서 보류했던 후보도 계약 payload의 `events`에 합쳐 전달합니다. 백엔드는 `evidence_status`를 읽어 근거가 미실행·영상 단독·음향 단독인 후보를 구분합니다.
- `audio_not_run`은 음향 근거가 실행되지 않았음을 뜻합니다. `audio_supported`는 영상·음향이 모두 지지한 후보, `visual_only`는 영상 후보에 겹치는 음향 근거가 없는 상태입니다. `audio_only_unverified`는 영상 후보 없이 음향에서만 포착된 미검증 이벤트입니다.
- `unverified_impact`의 `visual_score`는 `null`이며 `threshold`에는 오디오 임계값을 기록합니다.
- `transcript`와 `audio_events`의 시간도 같은 분석 타임라인을 사용합니다.

## 제외 정보

서비스 payload에는 다음 원본 영상 정보를 포함하지 않습니다.

- 영상 파일명, 파일 경로, 영상 ID
- 영상 전체 길이
- `video_meta`, `audio_track` 등 원본 영상·트랙 메타데이터
- 모델 체크포인트 경로와 프레임 샘플링 메타데이터

내부 분석용 `--out` 원시 JSON에는 위 메타데이터가 포함될 수 있습니다. 팀이나 서비스에 전달할 때는 원시 JSON 대신 `--contract-out`으로 만든 payload를 사용합니다.

## 생성 방법

```bash
python -m fusion.run input.mp4 \
  --ckpt checkpoints/best.pt \
  --out runs/raw-result.json \
  --contract-out runs/service-payload.json
```

`--out`은 Fusion 내부 분석용 원시 결과이고, `--contract-out`은 위 계약에 맞춘 서비스 전달용 JSON입니다. 두 경로는 서로 달라야 합니다. 이 옵션은 payload 파일만 생성하며 서버 API 호출이나 네트워크 전송은 하지 않습니다.
