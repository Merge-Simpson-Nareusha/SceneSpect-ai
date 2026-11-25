# W2 대시보드 갱신 done

- 한 일: `build_dashboard.py` 갱신. 허용 기준을 `config.json` `acceptance_proposed`에서 읽음(하드코딩 제거, "미확정(작업 채택)" 배지, 모듈에 기준 없으면 "기준 없음"). A0 3회를 exp_id/모듈/변종/입력으로 묶어 중앙값·범위·단계 막대·기준선 대비 배율 표시(장면 분할 행 강조). 정확도 탭을 R(2+1)D/CLIP/YAMNet 후보별 표로(값·기준·통과/미달/미결). 환경 배지(시작 load, 에뮬레이션, 속도 결론 불가). 진행표에 결과 매칭 열("미측정"). 외부 CDN 없음, 합성 데이터는 `--fixtures` 별도 파일.
- 산출물: `docs/reports/261124-11-quantization-experiments/dashboard.html`(18개 결과), `dashboard/build_dashboard.py`.
- 검증: 오류 없이 생성, 섹션 문자열·http 없음 검사(브라우저 미사용, 시각 확인 안 함).
- 키 매핑(config 기준키 -> JSON 실제 키): `flip_at_0.5` -> `flip_rate`(JSON의 flip_at_0.5는 건수), `embed_cosine_mean` -> `cos_mean`, 그 외 동일(`subclip_pearson/subclip_mae`, `cut_count_diff`, `e4_score_abs_mean`, `gate_flip_rate`). `cut_position_tol_s`는 판정 제외(리스트 아님). `official_57` 중첩값은 사용 안 함.
- 제외: `results/A0-fp32-baseline-import.json`(기준선 폴더에서 직접 만든 baseline과 중복), `accuracy/r2plus1d/fp32-repro-vs-baseline.json`(exp_id 없는 보조 JSON).
- 핵심 수치(생성 JSON): A0 장면 분할 중앙 229.8초 = 기준선 112.8초의 ×2.04(×2.01~×2.07).
- 이상: A0 run2 영상 점수화 336.2초(다른 run 271~272초)로 편차 큼. 시작 load 4.3~5.0.
- 조정자 요청: 후속 결과가 생기면 `python3 dashboard/build_dashboard.py`만 재실행. 사용자 확인: 허용 기준 확정(현재 작업 채택).
