# W1 Wave 1 완료 (측정 미실행, 드라이런만)

## 한 일 / 산출물
- `env/env_fingerprint.py`(P1), `harness/validate_result.py`(P2, jsonschema 있으면 사용·없으면 수동 검증), `harness/run_pipeline.py`(P4, `--dry-run` 포함), `harness/RUN-RECIPE.md`, `harness/DESIGN-A1-A5.md`
- `docs/reports/261124-11-quantization-experiments/results/A0-fp32-baseline-import.json` (기준선 변환, 재측정 아님)
- 테스트 입력: `runs/quantization/envs/W1/bad.json`(잘못된 JSON). venv는 만들지 않음(설치 없음; 시스템 python3의 jsonschema, `.venv`는 수동 폴백으로 둘 다 확인).

## 검증 (실제 실행)
- 변환 JSON: PASS(jsonschema, 수동 폴백 둘 다). bad.json: FAIL, 종료코드 1.
- `run_pipeline.py --exp-id A0 --input pilot-5min --dry-run`: 명령·지문·JSON 틀 출력 정상(락·컨테이너 없음).
- 변환 JSON 수치: elapsed 351.258s(fusion.run 범위), 단계 scene_split 112.75/video_score 204.956/audio_events 17.735s, 메모리 최대 4535 MiB(샘플 기준).

## Wave 2 A0 명령
`python tools/261124-02-quantization-experiments/harness/run_pipeline.py --exp-id A0 --input pilot-5min --cache warm --run 1`  (3회 반복은 run 증가; --cache는 상태 확인 후)

## 미확인 / 실패 가능
- 기준선의 캐시 상태·당시 이미지 ID·커밋, `/cache:ro`+`--network none`+`/app/speech/work` tmpfs로 실제 동작하는지(컨테이너 미실행이라 미시험). 상세는 RUN-RECIPE.md.
- 컨테이너 내 uid 10001이 `/out` 쓰기 가능한지, 라이브러리 버전 조회(`--with-libs`)는 미시험.
- 현재 host load 약 5–10(다른 컨테이너 가동 중): 측정 전 조정자 판단 필요. stale 락 자동 회수 없음.
## 조정자 요청 / 사용자 확인
- A0 실행 승인과 `merge-simpson_model-cache` 볼륨을 읽기 전용으로 재사용해도 되는지 확인 필요(기존 볼륨 수정 금지 규칙상 ro로 설계).
