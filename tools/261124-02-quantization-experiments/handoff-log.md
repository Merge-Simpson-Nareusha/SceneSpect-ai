# 인수인계 로그

사이클이 끝날 때마다 아래 형식으로 **맨 아래에 추가**한다. 실패 기록은 삭제하지 않는다.

```
## <날짜 시각> <작업 ID> · <페르소나> · <done|blocked|needs-user>
- 한 일:
- 실행한 명령/산출물 경로:
- 결과(JSON 경로, 핵심 수치 1~3개):
- 실패·이상(명령, 오류, 원인 가설, 재시도 횟수):
- 다음 사이클이 알아야 할 것:
- 사용자 확인이 필요한 것:
```

(아직 기록 없음)

## 2026-11-24 21:40 P3 · W2(대시보드 빌더) · done
- 한 일: build_dashboard.py 작성, 결과 없이 dashboard.html 생성, --fixtures로 6개 섹션 렌더(문자열 검사)
- 산출물: tools/261124-02-quantization-experiments/dashboard/{build_dashboard.py,done.md,fixtures/}, docs/reports/261124-11-quantization-experiments/dashboard.html
- 이상: 대시보드 허용 기준이 하드코딩(상관≥0.95, MAE≤0.05, 뒤집힘≤0.02)이라 W3 제안값(0.99/0.02/1%)과 다름 → config.json `acceptance_proposed`를 단일 출처로 추가, Z1에서 연동
- 가정: 정확도 JSON 키 subclip_pearson, subclip_mae, flip_at_0.5, boot95_lo/hi (W3/W4 산출 후 대조)
- 사용자 확인 필요: 허용 기준 확정, 브라우저 시각 확인

## 2026-11-24 21:45 P1·P2·P4 · W1(계측자) · done
- 한 일: env_fingerprint.py, validate_result.py(jsonschema+수동 폴백), run_pipeline.py(--dry-run), RUN-RECIPE.md, DESIGN-A1-A5.md, 기준선 변환 JSON(results/A0-fp32-baseline-import.json, 재측정 아님)
- 검증(조정자 재확인): 변환 JSON PASS, 드라이런 정상(락·컨테이너 미생성)
- 미확인: 컨테이너에서 /cache:ro + --network none + tmpfs 조합 동작, /out 쓰기, 라이브러리 버전 조회, 기준선 당시 캐시·이미지 ID·load
- 주의: 현재 host load 약 11.6(W3/W4 및 타 세션). A0는 부하 안정 후에만. stale 락 자동 회수 없음
- 사용자 확인 필요: A0 실행 승인, 기존 model-cache 볼륨 ro 재사용

## 2026-11-24 21:55 B2.1 · W4(변환자+정확도 감사자) · done (판정 미결)
- 한 일: ONNX fp32(335 MiB)에서 동적 int8 3후보(c1 91.3, c2 per-channel 91.7, c3 skip-tail 119.8 MiB), 오프라인 정확도(arm64, FP32와 같은 환경). 검증 재확인: accuracy/clip JSON 9개 PASS
- 핵심(JSON 인용): 임베딩 코사인 평균 fight-30s 0.980/0.984/0.986, pilot-5min 0.984/0.988/0.991. fight-30s 컷 F1(±0.2초) 0.875/0.857/0.857(제안 0.98 미달). c1은 spurious 컷 +4(+28.6%), c2·c3는 컷 수 동일. pilot-5min 모두 1숏 유지
- 이상: 로컬 arm64 FP32 fight-30s 15숏(기존 result.json 13숏, F1 0.923). 컷 14개 기준이라 컷 1개 차이가 F1 약 7%p — 평가 해상도가 거칠다. 원인 미조사. 첫 c3 시도(Gemm 없음)는 c2와 동일해 폐기(파일 남음). W4가 venv 안 torch를 2.7.1로 올림(자기 venv 한정)
- 조정자 메모: skip-tail(c3)이 코사인·컷 수 모두 가장 낫지만 크기 이득이 91→120MiB로 줄고 컷 F1은 c2와 같음
- 사용자 확인 필요: CLIP int8을 접을지 / 정적 양자화·컷 임계값(0.98 F1) 재검토 / 기준 확정
