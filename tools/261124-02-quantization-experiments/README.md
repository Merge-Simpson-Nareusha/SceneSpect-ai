# 양자화 실험 작업 폴더

계획: `docs/plans/261124-01-quantization-plan.md`, 순서: `docs/plans/261124-02-quantization-experiment-order.md`.

2026-11-28 종합 설계·실험 연혁: [보고서](../../docs/reports/261128-01-quantization-integration-and-experiment-history.md) · [대시보드](../../docs/reports/261124-11-quantization-experiments/dashboard.html). 아래 개요·실험 지시서는 작성 당시 계획/실행 절차 기록이다.

| 파일 | 역할 |
|---|---|
| `config.json` | 입력 영상 2개(pilot-5min, fight-30s), CPU 한도, 보정 목록, 결과 경로 |
| `make_calib_list.py` | PTQ 보정용 RWF-2000 train 클립 목록 생성(시드 42, 클래스별 100) |
| `calib-list.txt` | 위 스크립트 출력(영상 파일은 포함하지 않음) |

규칙
- `fusion/`은 수정하지 않는다. 계측·변환 스크립트는 이 폴더에 추가한다.
- test(`val/`)로 threshold·보정을 고르지 않는다(#16). 보정 목록은 train 전용.
- 결과 JSON 형식은 순서 문서 §5. 대시보드 도구는 `tools/261124-01-build-cpu-1gb-dashboard.py`를 재사용해 이 폴더에 추가한다.
