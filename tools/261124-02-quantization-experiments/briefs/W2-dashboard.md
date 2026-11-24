# W2 대시보드 빌더 (페르소나: 대시보드 빌더) — P3, Wave 3에서 Z1

**GOAL:** 결과 JSON 디렉터리를 읽어 정적 HTML 대시보드를 생성하는 `build_dashboard.py`를 만든다. 결과가 하나도 없어도 기준선만으로 렌더되고, 결과가 늘면 코드 수정 없이 반영된다.

소유 경로: `tools/261124-02-quantization-experiments/dashboard/`, 산출물 `docs/reports/261124-11-quantization-experiments/dashboard.html`.

재사용: `tools/261124-01-build-cpu-1gb-dashboard.py`를 **읽고** CSS 추출(원본 `docs/reports/261118-01-fusion-experiment-dashboard.html`을 참조하는 방식 포함)·`line_svg`·단계 색상·`mem_mib`/`hms` 패턴을 가져온다. 해당 파일은 수정하지 않는다(import하거나 필요한 부분만 복사).

입력: `results/*.json`(스키마 `schema/result.schema.json`), `accuracy/<model>/*.json`, 기준선 `docs/reports/261124-02-pilot-5min/{summary,result}.json`.

화면(탭 또는 섹션)
1. 진행표: `status.md`의 표를 파싱해 작업 ID·상태 표시(파싱 실패 시 숨김).
2. 모듈별 FP32 대 변종: 단계 시간·peak 메모리 막대(변종이 없으면 FP32만).
3. 동시 메모리 시계열 겹침(FP32 대 변종), CPU 한도선.
4. 전달 오버헤드 비율(A2 결과가 있을 때).
5. 정확도 Δ 표(상관, MAE, 0.5 뒤집힘, 부트스트랩 구간, 허용 기준 통과/미결 표기 — 기준값은 `config.json`에 없으므로 "제안값" 배지).
6. 환경 배지: `env`가 `local-amd64`이면 "속도 결론 불가" 표시, 실행 횟수·cold/warm.
외부 CDN·네트워크 사용 금지(정적 단일 HTML, 인라인 SVG). 한국어 UI.

테스트용 가짜 결과: 렌더 확인을 위해 `dashboard/fixtures/`에 스키마를 만족하는 합성 JSON 2~3개를 만들 수 있지만, **dashboard.html 본 산출물에는 합성 데이터를 섞지 않는다**(`--fixtures` 옵션으로 별도 파일 `dashboard-fixture.html` 생성).

완료 기준: `python3 dashboard/build_dashboard.py`가 결과 없이도 오류 없이 `dashboard.html` 생성, `--fixtures`로 모든 섹션 렌더 확인. 브라우저 열기는 하지 않는다(HTML을 파싱해 섹션 존재만 검증).
