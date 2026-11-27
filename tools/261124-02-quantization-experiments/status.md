# 작업 현황

최신 종합 설계·실험 연혁: [보고서](../../docs/reports/261128-01-quantization-integration-and-experiment-history.md) · [Mermaid 대시보드](../../docs/reports/261124-11-quantization-experiments/dashboard.html). Fusion runtime 통합은 미시작이다.

상태: `todo` / `doing` / `done` / `blocked` / `needs-user`. 조정자만 수정한다(사이클당 한 작업). 선행 조건이 모두 `done`이어야 시작.

| ID | 작업 | 페르소나 | 선행 | 상태 | 산출물 | 게이트 |
|---|---|---|---|---|---|---|
| P1 | 환경 지문 수집 스크립트, 스레드 env·이미지 ID 확인 후 `config.json` 보완 (W1) | 계측자 | – | done | `env_fingerprint.py`, config 갱신 | – |
| P2 | 결과 JSON 스키마 검증기 (W1) | 계측자 | – | done | `validate_result.py` | – |
| P3 | 대시보드 뼈대: 기준선 JSON을 스키마로 변환해 렌더 (W2) | 대시보드 빌더 | P2 | done | `dashboard/build_dashboard.py`, `261124-11-…/dashboard.html` (결과 없이·`--fixtures` 렌더 확인, 시각 확인은 미실시) | 기준은 `config.json` `acceptance_proposed`에서 읽음. 값 자체의 사용자 확정은 G2에서 대기 |
| P4 | 계측 하네스(단독·동시·파이프라인 호출, cgroup 수집), `fusion/` 미수정 (W1) | 계측자 | P1,P2 | done | `harness/` | – |
| A0 | FP32 5분 영상 3회 재현 | 계측자 | P4 | done (A0 r01~03은 허브 대기 포함이라 속도 기준에서 제외; A0b 3회 중앙값 421.5s=기준선+20.0%, 범위 411.2–431.2s) | A0*.json, A0b r01–03, A0-summary.md | 사용자 "계속 진행" 지시를 승인으로 해석(조정자 판단, 볼륨 ro). load(1분) ≥6이면 대기·보류 |
| A1 | 모듈 단독 FP32 4종 | 계측자 | A0 | done (단독 중앙값 scene 172.5/video 183.8/speech 47.3/audio 10.9s; RSS 피크 Whisper 3546·YAMNet 1847·R2+1D 1363·CLIP 1258MiB) | A1-*.json, A1-summary.md | – |
| A2 | 디코딩·입출력·전달 오버헤드 | 계측자 | A1 | done (video_score 디코딩 59%로 5% 기준 초과, scene 16%, wav·전달 ≤0.5%; scene_split 2배 원인=오프라인 env 미설정 허브 재시도 ~70s, 잔차 +33~49% 미확인) | A2-*.json, A2-summary.md, SCENE-SPLIT-ISOLATION.md | – |
| A3 | Whisper∥R(2+1)D 동시 vs 단독 | 계측자 | A1 | done (3/3 JSON 검증 PASS; 중앙 245.1초, RSS 3512.8 MiB) | `results/A3-fp32-concurrent-pilot-5min-r01..r03.json` | local-amd64, 속도 결론 아님 |
| A4 | 모델 해제·메모리 누적 | 계측자 | A1 | done (3/3 JSON 검증 PASS; GC+trim 직후 RSS 1093–1179 MiB) | `results/A4-fp32-membound-pilot-5min-r01..r03.json` | 두 모델 참조별 수명 분리 측정은 아님 |
| A5 | YAMNet 스레드 대조군 | 계측자 | A1 | done (12/12 기존 JSON + r07 PASS; t1 r02 load gate 위반 제외, valid r01/r03/r07 중앙 18.87s [13.18,24.09]; t2/t3/t4 각 3회 PASS) | `results/A5-fp32-t{1..4}-pilot-5min-r01..r03.json`, `A5-fp32-t1-pilot-5min-r07.json` | `local-amd64`; 속도 결론 아님 |
| A6 | Phase A 분석·우선순위 확정 | 성능·메모리 분석가 | A0–A5 유효 반복 | needs-user (분석 완료; 근거상 디코더 분리 측정 우선 권고, 사용자 선택 대기) | `docs/reports/261127-01-quantization-phase-a-analysis.md` | A2 video_score seek/read 59%; 순차 경로와 frame 재사용 이득 미측정. 선택 전 Bx.2 보류 |
| B1.1 | R(2+1)D int8 변환(ONNX 동적·정적 QDQ) + 오프라인 정확도 (W3) | 변환자→정확도 감사자 | – | done (dense 평가에서 static 7/885=0.79%, 공식 subset 1/56=1.79%; RWF official val 400개 고정 threshold 평가 추가: static flip 0/400, dynamic 5/400) | `quant-r2plus1d/`, `accuracy/r2plus1d/B1.1-*.json` 6개, 뒤집힘 분석 `docs/reports/261127-02-r2plus1d-flip-analysis.md`, RWF 결과 `docs/reports/261127-03-r2plus1d-rwf2000-official-val-once.json` 및 해석 보고서 | static은 현 제안 기준에서 RWF 점수 보존 gate 통과, dynamic은 flip gate 초과. 전체 최종 판정은 기준 사용자 확정 전 hold |
| B1.2–4 | R(2+1)D 단독·파이프라인·동시 메모리 | 계측자→분석가 | B1.1 정확도 판정, A0, ONNX 추론 래퍼(W1) | needs-user | 결과 JSON | 정확도 gate·A6 우선순위 미확정 |
| B2.1 | CLIP 동적 int8 변환 3후보 + 오프라인 정확도 (W4) | 변환자→정확도 감사자 | – | done (판정: 제안 기준 불통과, 미결) | `quant-clip/`, `accuracy/clip/*.json` 9개(검증 PASS), `runs/quantization/clip/` | 기준 미확정. fight-30s FP32가 로컬 15숏 vs 기준 13숏(F1 0.92)이라 비교 기준 자체가 흔들림 |
| B2.2–4 | CLIP 단독·파이프라인·동시 메모리 | 계측자→분석가 | B2.1 통과 | needs-user | `queue/B2.2-*.json` 2건 대기 | 정확도 불통과 — 측정 진행 여부 사용자 결정(접기/정적 양자화/기준 재검토) |
| B3.1 | YAMNet ONNX fp32 + 동적 int8 변환, 오프라인 정확도 (W5) | 변환자→정확도 감사자 | – | done (판정: 평균 기준 통과, 게이트 뒤집힘 기준 불통과, 미결) | `quant-yamnet/`, `accuracy/yamnet/B3.1-*.json` 2개(검증 PASS), `runs/quantization/yamnet/*.onnx` | 양성 표본 11개뿐이라 불확실. TFLite int8·59클립 보조 평가 미실시 |
| B3.2–4 | YAMNet 단독·파이프라인·동시 메모리 | 계측자→분석가 | B3.1, A0 | needs-user | 결과 JSON | 제안 gate 뒤집힘 초과, 정확도 기준·A6 우선순위 미확정; 변환본 출처는 로컬 확보분 |
| C1 | 통과본 누적 조합 | 계측자→분석가 | B3 판정 | todo | 결과 JSON | – |
| C2 | 60분 e2e 대조 (60분 결과 폴더 생성 확인됨) | 분석가 | C1, 옆 세션 결과 존재 | todo | 대조 표 | 결과 폴더 생성 대기(읽기만) |
| C3 | Linux 서버 반복 | 계측자 | C1, 서버 확보 | blocked | 결과 JSON | 서버 접근·사양 확인 |
| Z1 | 대시보드 최종 생성 | 대시보드 빌더 | 가능한 모든 결과 | doing (RWF·로컬 후속 파일럿 반영 후 실험 74개 + 기준선 1개; 결과 갱신 때 재생성) | `docs/reports/261124-11-quantization-experiments/dashboard.html` | 정확도·우선순위 결정 전 최종판 아님 |
| Z2 | 최종 보고서·결정 로그·이슈 갱신 | 기록관 | Z1 | todo | 보고서 | 검증된 작업 파일은 자동 commit, 이슈 편집·push는 사용자 요청 시 |


갱신 규칙: 조정자(메인 세션)만 수정. 워커 완료 알림 후 반영. 번호·경로·소유권은 `261124-06-parallel-orchestration.md`. B1.1·B2.1은 원 순서(A6 이후)의 예외로 Wave 1 병행(오프라인, 측정 없음).

<!-- LOCAL_BATCH_PROGRESS_START -->
| ID | 작업 | 페르소나 | 선행 | 상태 | 산출물 | 게이트 |
|---|---|---|---|---|---|---|
| A7 | video_score seek vs sequential decoder | Experiment Runner | A2 | done · parity exact; seek=54.44s sequential=27.10s | `261127-05-local-quantization-batch-progress.json` | 로컬 ARM64 1쌍; production 코드 변경 없음 |
| B1.2 | R2+1D local ARM64 runtime pilot | Experiment Runner | A7, B1.1 | done · Torch FP32, ONNX FP32, static QDQ each measured once | `261127-05-local-quantization-batch-progress.json` | 한 변형 1회; Linux x86 결론 아님 |
| B2.0 | CLIP fight-30s FP32 baseline repeat | Experiment Runner | B2.1 FP32 기준 불일치 | done · cuts across three fresh processes: [14, 14, 14] | `261127-05-local-quantization-batch-progress.json` | 같은 fight-30s 입력; 기준 재현 전용 |
| D1 | 폭력·비폭력 외부 데이터 권한·취득·manifest | Data curator | 출처·용량 검토 | done · AIRTLab 및 VID archive checksum/manifest 완료; VID duplicate 2개 제거 | `data/261128-01-quantization-labeled-video/quant-eval-manifest.csv`, `docs/plans/261128-02-quantization-labeled-video-experiment-plan.md` | test 입력 기준 비폭력 0.844 GiB / 폭력 1.132 GiB; 원본은 로컬 전용 |
| D2 | 외부 라벨 영상 R(2+1)D 고정 threshold 평가 | Accuracy auditor | D1 manifest 검증 | done · AIRTLab+VID 697/697, 네 후보 전부 성공, 실패 0 | `docs/reports/261128-02-quantization-labeled-video-experiment/accuracy/airtlab-vid-r2plus1d.json` | dynamic task metric 최고이나 flip 1.43%로 임시 1% 초과; static 출력 보존 우위; 모두 runtime 채택 hold |
<!-- LOCAL_BATCH_PROGRESS_END -->
