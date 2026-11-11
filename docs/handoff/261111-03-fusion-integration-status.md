# Fusion 연동 진행 현황 및 확인 요청

## 현재 상태

Fusion은 영상 분석 결과를 서비스 payload JSON으로 생성할 수 있습니다. 현재 코드는 payload를 파일로 저장하며, BE API로 전송하거나 서버에 저장하지 않습니다.

```bash
python -m fusion.run <영상경로> \
  --ckpt <체크포인트경로> \
  --out runs/raw-result.json \
  --contract-out runs/service-payload.json
```

서비스 연동에는 `--contract-out` 결과를 사용합니다. `--out` 원시 결과에는 영상 파일 경로·미디어 메타데이터 등이 들어갈 수 있습니다.

## 완료된 작업

- Fusion 원시 결과를 서비스 payload v1.0으로 변환하는 serializer 구현
- `--contract-out`으로 서비스 payload JSON 파일 생성
- payload의 필드·시간 단위·이벤트 상태 및 제외 정보를 문서와 JSON Schema로 정리
- 실제 분석 결과에서 생성한 payload 예시 보관
- FastAPI에 payload 검증 endpoint 추가. 형식 검증만 하며 결과를 저장하거나 BE로 전송하지 않음

## 관련 코드와 문서

| 위치 | 내용 |
|---|---|
| [`fusion/contract.py`](../../fusion/contract.py) | 원시 Fusion 결과를 서비스 payload v1.0으로 변환 |
| [`fusion/run.py`](../../fusion/run.py) | 분석 실행 및 `--contract-out` 파일 생성 |
| [`fusion/api.py`](../../fusion/api.py) | payload 검증 모델과 검증 endpoint |
| [`app.py`](../../app.py) | FastAPI 앱에 Fusion 검증 endpoint 연결 |
| [`261110-06-fusion-domain-data-contract.md`](../plans/261110-06-fusion-domain-data-contract.md) | payload 필드와 BE 저장·해석 규칙 |
| [`261110-08-fusion-service-payload.schema.json`](../plans/261110-08-fusion-service-payload.schema.json) | payload v1.0 JSON Schema |
| [`261110-09-fusion-service-payload-actual.json`](../reports/261110-09-fusion-service-payload-actual.json) | 실제 분석 결과로 만든 payload 예시 |
| [`261110-02-current-runtime-architecture.md`](../plans/261110-02-current-runtime-architecture.md) | 원시 결과와 서비스 payload의 차이, 생성 경로 |
| [`261111-01-fusion-api-openapi.yaml`](../plans/261111-01-fusion-api-openapi.yaml) | 현재 구현된 payload 검증 endpoint Swagger. 저장 API가 아님 |

## Payload에 이미 정해진 내용

- `schema_version`은 `1.0`입니다.
- 본문은 `shots`, `events`, `settings`로 구성되며, JSON Schema가 허용 필드와 형식을 정의합니다.
- `start_ms`와 `end_ms`가 기준 시간입니다. 표시용 문자열은 `HH:MM:SS.mmm`입니다.
- `shot_id`와 `event_id`는 payload 안에서만 고유합니다. `analysis_id`는 payload에 포함되지 않습니다.
- `events`는 검토 대상 후보입니다. `visual_score`만으로 확정 판정을 뜻하지 않으며 초기 `review_status`는 `pending`입니다.
- payload에서 영상 파일명·경로·ID와 모델 체크포인트·프레임 샘플링 정보는 제외됩니다.
- 이벤트에는 전사 텍스트가 포함될 수 있습니다. 현재 텍스트는 사람 검수 전 모델 산출물입니다.

## BE에 확인·제공 요청할 내용

1. 환경별 실제 API 주소(개발·스테이징·운영)
2. 인증 방식, 서비스 자격 증명 발급·전달·갱신 절차
3. `analysis_id` 발급 주체와 ML 실행 시 해당 ID를 전달하는 방법
4. 요청 본문 최대 크기 및 Fusion payload v1.0 수용 여부
5. OpenAPI에 적힌 path, method, 저장·재전송 규칙 및 성공/실패 응답 형식의 BE 구현 가능 여부
6. 요청 제한 시간, 재시도·속도 제한 규칙 및 오류 추적용 request ID
7. ML 실행 환경에서 BE 주소로 연결할 수 있도록 필요한 DNS·방화벽·TLS 인증서 조건
8. 전사 텍스트와 분석 근거의 저장 기간 및 접근 권한

## 아직 합의되지 않은 점

- BE의 저장 endpoint는 OpenAPI에 적힌 규격대로 구현되지 않았으며, 실제 환경별 서버 주소도 정해지지 않았습니다.
- ML 코드에 BE로 payload를 보내는 HTTP client는 없습니다.
- [`261111-02-fusion-result-storage-api.yaml`](../plans/261111-02-fusion-result-storage-api.yaml)은 Fusion 저장 API의 path, method, 요청·응답 형식과 상태 코드를 정의합니다. 실제 서버 주소와 인증 정보는 BE가 제공해야 합니다.
- 코드와 문서 변경은 로컬 `feature/261111-01-fusion-api-endpoint` 브랜치에 있습니다. 원격 push는 완료되지 않았습니다.

## 확인 완료 기준

위 요청 항목에 대한 BE 답변을 받고 ML 실행 환경에서 연결 정보와 네트워크를 구성하면 저장 연동 구현을 시작할 수 있습니다.
