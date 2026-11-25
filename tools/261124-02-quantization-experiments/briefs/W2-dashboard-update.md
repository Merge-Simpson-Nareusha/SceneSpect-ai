# W2 대시보드 갱신 (대시보드 빌더) — Z1 선행

**GOAL:** 지금까지 쌓인 결과(A0 r01~r03, 기준선, 정확도 JSON 3종)를 모두 보여 주고 허용 기준을 `config.json` 단일 출처에서 읽는 대시보드를 만든다. 측정 결과가 늘면 코드 수정 없이 반영된다. **CPU를 거의 쓰지 말 것(측정 중일 수 있음).**

읽기: `briefs/00-common.md`, `dashboard/done.md`, `dashboard/build_dashboard.py`, `config.json`(`acceptance_proposed`), `status.md`, `results/*.json`, `accuracy/*/*.json`. 소유: `dashboard/`, 산출 `docs/reports/261124-11-quantization-experiments/dashboard.html`. 브라우저 열기 금지(HTML 문자열 검사).

작업
1. 허용 기준을 하드코딩 대신 `config.json`의 `acceptance_proposed`에서 읽고 "미확정(작업 채택)" 배지를 표시. 키가 없으면 해당 판정은 "기준 없음".
2. A0 실행 3회를 한 행으로 묶어 중앙값·범위·단계별 막대, 기준선 대비 배율 표시. scene_split가 약 2배로 일정함을 눈에 띄게(편차 범위 표시).
3. 정확도 탭: R(2+1)D(동적/정적), CLIP 3후보, YAMNet 동적 int8을 후보별 표로(지표·통과/미달/미결, 기준값 병기). JSON 키가 다르면 실제 키에 맞게 코드를 고치고 `dashboard/done.md`에 키 매핑을 남긴다.
4. 환경 배지: A0 실행별 시작 load, 에뮬레이션 표기, "속도 결론 불가".
5. 후속 측정(A1, A2, B1.2~)이 생기면 자동 포함되도록 `exp_id` 기준 그룹핑. 결과 없는 항목은 "미측정"으로 표시.
6. 합성 데이터는 본 산출물에 섞지 않는다(`--fixtures`는 별도 파일). 외부 CDN 금지.

완료 기준: `python3 dashboard/build_dashboard.py`가 오류 없이 dashboard.html 생성, 섹션 문자열 검사 통과. `dashboard/done-update.md`와 15줄 이내 보고.
