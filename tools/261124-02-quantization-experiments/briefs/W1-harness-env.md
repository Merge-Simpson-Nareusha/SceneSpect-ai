# W1 계측·환경 (페르소나: 계측자) — Wave 1: P1–P4 / Wave 2: A0–A5, 측정 큐

**GOAL:** 같은 영상·CPU 한도 4에서 Fusion을 안전하게 반복 측정하고, 모든 실행이 스키마를 만족하는 결과 JSON과 환경 지문을 남기는 하네스를 완성한다. Wave 1은 **측정을 실행하지 않는다**(드라이런만).

소유 경로: `tools/261124-02-quantization-experiments/{harness,env}/`, `docs/reports/261124-11-quantization-experiments/results/`, `runs/quantization/envs/W1/`, `runs/quantization/measure.lock`.

작업
1. **P1 환경 지문** `env/env_fingerprint.py`: git 커밋·브랜치, `docker image inspect fusion-api:local` ID, 라이브러리 버전, 스레드 env, load average, 시각을 JSON으로 출력. 기존 Docker 컨테이너/이미지는 읽기만.
2. **P1 기준선 실행 설정 확인**: `docker compose` 설정(`compose.yaml`, 필요하면 `compose.gpu.yaml` 제외 사유 확인)과 `docs/reports/261124-02-pilot-5min/summary.json`으로 파일럿이 쓴 CPU 한도·스레드 env·모델 캐시 방식을 알아내 `harness/RUN-RECIPE.md`에 재현 명령(프로젝트명 `quant45`, 컨테이너 `quant45-*`, 호스트 포트 미사용)으로 기록. 확인 못한 값은 "미확인"으로 표기하고 추측하지 않는다.
3. **P2** `harness/validate_result.py`: `schema/result.schema.json`로 JSON 검증(필요하면 jsonschema를 자기 venv에 설치, 없으면 필수키 수동 검증으로 대체). 샘플 JSON 1개를 기준선(`261124-02-pilot-5min/summary.json`)에서 변환해 `results/A0-fp32-baseline-import.json`으로 저장하고 검증 통과 확인.
4. **P4** `harness/run_pipeline.py`(+ 필요한 셸): ① 측정 락 획득/해제 ② 일회성 컨테이너로 `python -m fusion.run` 실행(영상은 읽기 전용 마운트, 결과 JSON·로그는 results/에) ③ cgroup/`docker stats` 기반 CPU·메모리 시계열 수집(기존 파일럿의 `cpu_samples` 방식과 호환) ④ 결과 JSON 생성·검증. `--dry-run`은 컨테이너를 띄우지 않고 명령·지문·JSON 틀만 출력. 단독 모듈 호출(A1)과 동시 vs 단독(A3)은 `fusion/`을 수정하지 않는 래퍼 스크립트 설계만 `harness/DESIGN-A1-A5.md`에 기술(실제 구현은 Wave 2).
5. 드라이런과 검증기 테스트(실패 입력 1개 포함)를 실행해 통과를 보인다.

완료 기준: 위 파일 존재, `validate_result.py`가 기준선 변환 JSON을 통과시키고 잘못된 JSON을 거부, `run_pipeline.py --dry-run` 정상. `done.md`에 Wave 2의 A0 실행 명령 한 줄과 미확인 항목을 남긴다.
