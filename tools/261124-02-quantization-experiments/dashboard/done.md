# W2 done

- 한 일: `build_dashboard.py` 작성(진행표, 모듈별 FP32 대 변종, 메모리·CPU 시계열 겹침+한도선, A2 오버헤드, 정확도 Δ 표, 환경 배지). CSS는 261118 대시보드에서 추출, 외부 네트워크 없음.
- 산출물: `dashboard/build_dashboard.py`, `dashboard/fixtures/f1-f3.json`(합성), `dashboard/dashboard-fixture.html`, `docs/reports/261124-11-quantization-experiments/dashboard.html`(기준선만, 합성 미포함).
- 검증: 결과 없이 실행 OK(기준선 1개), `--fixtures`로 6개 섹션 헤더·SVG·통과/미달·"속도 결론 불가" 문자열 확인(HTML 파싱만, 브라우저 미사용, 시각 확인은 안 함).
- 가정: 정확도 JSON은 평면 dict 또는 스키마형(`accuracy` 키), 키는 subclip_pearson/subclip_mae/flip_at_0.5/boot95_lo/hi. 제안 기준값(상관>=0.95, MAE<=0.05, 뒤집힘<=0.02)은 임의 제안 배지.
- 기준선은 env local-amd64로 표기되어 "속도 결론 불가" 배지가 붙음.
- 조정자 요청: 허용 기준 확정, W3/W4 정확도 JSON 키 이름 확인. 사용자 확인: 위 기준값.
