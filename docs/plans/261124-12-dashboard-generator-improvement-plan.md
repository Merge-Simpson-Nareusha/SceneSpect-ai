# 대시보드 생성기 보완 계획

- 작성일: 2026-11-24 · 결정 기록: `_wiki/decisions/2026-11-24-merge-simpson-dashboard-generator-improvement.md`
- 대상: `tools/261124-01-build-cpu-1gb-dashboard.py`(생성기), `tools/261124-02-serve-dashboard.py`(로컬 서버)
- 산출물 기준: `docs/reports/261124-04-cpu-1gb-dashboard.html`(60분 영상 FP32 기준선 + 영상 뷰어)

## 1. 범위와 경계

| 구분 | 내용 |
|---|---|
| 한다 | 위 두 파일의 결함 수정, 하드코딩 제거, 템플릿 분리, 테스트·검증 추가 |
| 하지 않는다 | `fusion/` 수정, FP32 대 양자화 변종 비교 화면(W2 소유), 모델 재측정, 정확도 평가 |
| 읽기만 | `docs/reports/261124-11-quantization-experiments/`, `tools/261124-02-quantization-experiments/`(조정자 소유), `261124-03-cpu-1gb-full/` 결과 JSON |
| 규칙 | worktree·브랜치 전환 금지(`experiment/#45-fusion-quantization` 공유), 이 작업의 파일만 stage·commit, push·PR 없음 |

## 2. 현황 진단 (확인한 것만)

| ID | 문제 | 근거 | 영향 |
|---|---|---|---|
| D1 | **서버 Range 결함**: `bytes=-N`(끝에서 N바이트)이 앞 N+1바이트를 반환, 파일 끝을 넘는 시작 오프셋이 `206`+잘못된 `Content-Range`로 응답(416이어야 함) | curl 재현(11/24, 서버 포트 8765) | 일부 브라우저의 영상 메타데이터 탐색·재생 실패 가능 |
| D2 | **CPU 400% 초과 해석 근거 없음**: 대시보드 주석은 "샘플링 오차"라 적었으나 표본 1,715개 중 529개(31%)가 400% 초과, 최대 519% | `261124-03-cpu-1gb-full/summary.json` 집계 | 보고서의 해석 오류 가능. 원인 미확인 |
| D3 | CSS를 11/18 대시보드 HTML에서 정규식으로 추출 | 생성기 `re.search(r"<style>…")` | 원본 HTML이 바뀌면 생성기가 깨짐 |
| D4 | 뷰어 JS가 Python 문자열 안에 있고 `{}`를 이중 이스케이프 | 생성기 말미 템플릿 | 수정 시 깨지기 쉽고 린트 불가 |
| D5 | 영상명·제목·해상도(1280×720)·라이선스·단계→모델 매핑·비음성 문구 `[(끄덕끄덕)]`가 코드에 하드코딩 | 생성기 `MODELS`, `NOISE`, `VIDEO_SRC`, 환경 카드 | 다른 영상·다른 실행에 재사용 불가 |
| D6 | 병렬 단계(영상 점수화∥음성 인식)의 CPU·메모리가 단계별로 따로 표시되어 중복 집계처럼 읽힘 | 대시보드 모델별 표 | 단독 점유량으로 오해 가능(주석은 있음) |
| D7 | 시작 시각(`t0`)을 `subprocess_ms`와 `elapsed_ms` 차로 추정(±1초) | 생성기 `t0` 계산 | 시간축 정렬 오차를 화면에 표시하지 않음 |
| D8 | **검증 부재**: 단위 테스트 없음, 브라우저 렌더 확인 못 함(Chrome 미설치, Playwright 실행 불가), JS는 `node --check` 문법만 확인 | 11/24 세션 | 뷰어 런타임 오류를 발견하지 못할 수 있음 |
| D9 | `mem_mib`·`hms`·`line_svg`·CSS 추출이 W2 빌더(`dashboard/build_dashboard.py`)에 복사되어 중복 | W2 `done.md`, 두 파일 비교 | 한쪽만 고치면 값이 어긋남 |

## 3. 작업 항목

| ID | 작업 | 해결 | 완료 기준 | 우선 |
|---|---|---|---|---|
| G1 | 서버 Range 수정: 접미 범위, 범위 초과 시 `416`+`Content-Range: bytes */size`, 잘못된 범위는 전체 응답 | D1 | curl 3종(`-500`, `0-0`, 끝 초과) 기대 응답, 영상 탐색 확인 | 높음 |
| G2 | CPU 초과 표본 원인 확인: 컨테이너 cgroup `cpu.stat` 사용량 증가분과 `docker stats` 표본 비교(5분 시험 재측정은 하지 않고 기존 `summary.json`과 컨테이너 로그로 가능한 범위만). 원인 미확정이면 문구를 "한도 초과 표본 N개(31%), 원인 미확인"으로 교체 | D2 | 대시보드 주석에서 근거 없는 "샘플링 오차" 삭제, 초과 표본 수·비율 표시 | 높음 |
| G3 | CSS를 `tools/261124-01-dashboard-assets/dashboard.css`로 복사(원본은 읽기만), 생성기는 이 파일을 읽음 | D3 | 11/18 HTML 없이 생성 성공, 출력 CSS 동일(해시 비교) | 중간 |
| G4 | 뷰어 JS를 `viewer.js`로 분리하고 빌드 시 인라인, 데이터는 JSON만 치환 | D4 | `node --check viewer.js` 통과, 출력 HTML 동작 동일 | 중간 |
| G5 | 입력 일반화: `--source data/…/source.json`에서 제목·채널·라이선스·sha256·경로 읽기, 해상도·길이는 `ffprobe` 또는 `result.json`에서, 모델 매핑은 `models.json`(단계→모델·정밀도·근거), 비음성 판정은 `^\[.*\]$` 정규식 설정 | D5 | 5분 시험 데이터로도 코드 수정 없이 생성 | 중간 |
| G6 | 병렬 단계 표기: 단계 시간 겹침 구간(영상 점수화∥음성 인식)을 계산해 "겹침 N분"과 단독 구간 CPU를 표에 추가, 병렬 단계 행에 묶음 표시 | D6 | 표에서 겹침 구간이 시각적으로 구분됨 | 낮음 |
| G7 | 시간축 오차 표시: `t0` 추정 오차(±1초)를 범례에 명시, 가능하면 `summary.json`의 관측 시각으로 대체 | D7 | 범례에 오차 표기 | 낮음 |
| G8 | 테스트: `tests/test_dashboard_builder.py` — 5분 시험 JSON(`261124-02-pilot-5min`)으로 생성 후 KPI·단계 시간·막대 개수·`vdata` JSON을 원본 JSON과 대조, 서버 Range 케이스 포함 | D8 | `pytest tests/test_dashboard_builder.py` 통과(실행 수 명시) | 높음 |
| G9 | 브라우저 렌더 스모크: Playwright 브라우저 설치 후 탭 전환·막대 클릭 시 `video.currentTime` 변화·콘솔 오류 0 확인, 스크린샷 저장 | D8 | 스크린샷과 콘솔 로그 첨부. **설치 승인 필요(needs-user)** | 높음 |
| G10 | 뷰어 보강: 영상 로드 실패(`error` 이벤트) 시 서버 실행 안내 표시, `.vseg`에 `aria-label`, 모바일 레이아웃 확인 | 접근성·안내 | G9 스모크에서 확인 | 낮음 |
| G11 | 공용 모듈 제안: `mem_mib`·`hms`·`line_svg`·CSS 로드를 `tools/261124-01-dashboard-assets/common.py`로 추출. **W2 빌더 교체는 조정자 승인 후** | D9 | 제안서만 작성, W2 파일 미수정 | 낮음 |

## 4. 수행 순서

1. G1, G2 (결함·해석 오류 먼저) → 커밋 1
2. G8 테스트 골격 작성 후 G3·G4·G5 리팩터링(테스트로 출력 동일 확인) → 커밋 2
3. G6·G7·G10 → 커밋 3
4. G9 브라우저 스모크(승인 후), 스크린샷·콘솔 로그와 함께 이 계획서 하단에 "결과" 절을 추가해 기록
5. G11 제안은 조정자 세션에 메시지로만 전달

각 단계는 이 작업이 만든 파일만 stage하고, 다른 세션의 미커밋 변경(`tools/261124-02-quantization-experiments/` 등)은 건드리지 않는다.

## 5. 관련 문서와 용도

| 문서 | 용도 | 권한 |
|---|---|---|
| `tools/261124-01-build-cpu-1gb-dashboard.py` | 보완 대상(G3~G7, G10) | 수정 |
| `tools/261124-02-serve-dashboard.py` | 보완 대상(G1) | 수정 |
| `docs/reports/261124-04-cpu-1gb-dashboard.html` | 회귀 비교 기준(리팩터링 전후 출력 대조) | 재생성 |
| `docs/reports/261124-03-cpu-1gb-full/{summary,result}.json` | 60분 입력 데이터, G2 표본 집계 | 읽기 |
| `docs/reports/261124-02-pilot-5min/{summary,result}.json` | 테스트 입력(작고 빠름), G5 일반화 검증 | 읽기 |
| `data/261124-01-cpu-1gb/source.json` | 영상 출처 메타(G5 입력) | 읽기 |
| `docs/reports/261118-01-fusion-experiment-dashboard.html` | CSS·뷰어 코드 원형(G3 복사 원본) | 읽기 |
| `docs/reports/261117-03-cpu-model-benchmark.md` | 해석 범위 문구, 재현성 항목(모델 해시·캐시 크기) 출처 | 읽기 |
| `docs/reports/261118-02-fusion-cpu-allocation.md` | CPU 한도별 처리 시간 비교(G2에서 한도 해석 교차 확인) | 읽기 |
| `docs/plans/261124-01-quantization-plan.md` | 양자화 목적·후보·허용 기준(대시보드가 최종에 보여줄 지표) | 읽기 |
| `docs/plans/261124-02-quantization-experiment-order.md` | 결과 JSON 형식(§5), 실험 순서 | 읽기 |
| `tools/261124-02-quantization-experiments/schema/result.schema.json` | 변종 결과 계약(G5 모델 매핑·G11 공용 모듈이 따를 필드) | 읽기 |
| `tools/261124-02-quantization-experiments/dashboard/build_dashboard.py`, `briefs/W2-dashboard.md`, `dashboard/done.md` | W2 범위·중복 확인(D9, G11) | 읽기 |
| `tools/261124-02-quantization-experiments/261124-06-parallel-orchestration.md` | 경로 소유·git·환경 규칙(경계 확인) | 읽기 |
| `tools/261124-02-quantization-experiments/status.md`, `handoff-log.md` | 조정자 전용 현황(Z1 대시보드 최종 생성과 연계) | 읽기 |
| `AGENTS.md`(프로젝트), `../AGENTS.md`(워크스페이스) | 산출물 위치·`MMNN-` 이름·결정 기록 규칙 | 읽기 |
| `_wiki/decisions/2026-11-24-merge-simpson-dashboard-generator-improvement.md` | 이 계획의 결정 기록 | 작성함 |
| `_wiki/decisions/2026-11-24-fusion-quantization-experiment-order.md` | 관련 실험 순서 결정 | 읽기 |
| `_wiki/projects/Merge-simpson.md` | 프로젝트 허브(검증된 내용만 갱신, 이번에는 미수정) | 읽기 |

## 6. 미확인·열린 질문

- G2: 400% 초과가 Docker Desktop 지표 특성인지 amd64 에뮬레이션 때문인지 미확인.
- G9: Playwright 브라우저 설치 승인이 필요하다.
- G11: W2 빌더가 공용 모듈을 import하게 바꿀지 조정자 결정이 필요하다.
- 이 계획은 코드 변경을 포함하지 않는다. 실행은 사용자 승인 후 시작한다.
