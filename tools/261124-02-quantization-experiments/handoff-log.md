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

## 2026-11-27 Goal 분할 및 Phase A 결과 감사 · Conductor / Profiler / Perf Analyst
- 범위: 미완료 양자화 작업을 선행 순서로 정리하고 현재 상태의 Phase A 결과를 검증·기록.
- 페르소나 적용: 조정자는 순서·gate 관리, 계측자는 기존 결과물 감사, 성능·메모리 분석가는 A6 요약. 한 사이클에 한 역할 원칙 유지.
- 검증: A0b 3개, A3 3개, A4 3개, A5 스레드별 3회(총 12개) 결과 JSON 모두 `harness/validate_result.py` PASS. 기존 JSON과 raw 산출물은 변경하지 않음.
- 핵심: A0b 전체 중앙 421.53초(범위 411.20–431.17); A3 경과 중앙 245.07초/RSS 3512.8 MiB; A4 명시적 GC+trim 후 RSS 1093–1179 MiB; A5 audio_events 중앙값 t1/t2/t3/t4=14.54/11.52/11.28/10.94초. 상세·환경 한계는 `docs/reports/261127-01-quantization-phase-a-analysis.md`.
- 계획: `docs/plans/261127-01-quantization-goal-breakdown.md`에 G0–G5와 의존성 기록.
- 상태: A3–A5 `done`, A6 `needs-user`. A2 video_score 디코딩·읽기 비율 약 59%로 우선순위가 기존 양자화 진행 순서와 달라질 수 있음. 사용자가 양자화 runtime 우선 진행 또는 디코딩 병목 조사 우선을 선택하기 전 Bx.2·Fusion 통합 보류.
- 추가 gate: 정확도 기준 확정·독립 label 평가 split·CLIP FP32 기준 안정성은 후속 accuracy 계획의 미완료 선행조건. Linux x86 환경 확보 전 local-amd64 속도 결론 불가.
- 시도 실패: validator 도움말 인자 오용은 파일 경로 `FileNotFoundError`, 집계 스크립트의 glob 패턴 오기는 결과 3개만 찾아 assertion 실패로 끝남. 인자·패턴을 바로잡아 재실행했고 A0b 및 A3–A5 결과 21개 전부 PASS. 실험 실행 실패는 아님.
- 추가 품질 감사: public 측정 JSON의 elapsed/stage 값이 `_raw/*/result.json` 원본의 performance와 21/21회 일치. A5 t1 r02 `host_load_1m=8.41`은 시작 load gate `<6` 위반이라 유효 반복에서 제외. t1 유효 반복을 r07로 보충 완료.
- A5 t1 재측정 실패: r04 sandbox Docker socket permission denied; r05 escalated 컨테이너는 wrapper에 필수 `--module`을 넘기지 않아 종료; r06은 `--dry-run`이 `--` 뒤로 전달돼 실제 Docker 호출이 sandbox permission denied. 세 실행 모두 결과 JSON은 없고 raw 로그만 보존. 실행 지시서 재시도 한도에 도달해 중단했고, lock은 해제 상태 확인.
- 조치: `run_pipeline.py` 수정 후 새 사이클에서 A5 t1 r07 실행을 재개.

## 2026-11-27 A5 재개 · Conductor / Profiler · done
- 근거: 이전 r05 실패에서 `run_pipeline.py --module`이 측정 JSON metadata만 채우고 `wrap_module.py`로 전달되지 않음을 확인. r04/r06은 sandbox Docker socket 권한 문제.
- 변경: `run_pipeline.py --wrap wrap_module`일 때 `--module`을 wrapper argv에 자동 추가하고, 기본값 `pipeline`이면 실행 전에 오류 처리.
- 검증: `--dry-run`에서 `--module audio_events`가 wrapper 명령에 포함되고, 생략하면 parser 종료코드 2로 중단됨.
- 실행: r07은 iso_matrix가 load 6.01에서 대기한 뒤 load 4.45일 때 시작. fingerprint load 4.65, 측정 락 held, cache ro, network none, 1-thread env. JSON schema PASS.
- 결과: audio_events 단계 24.089초, elapsed 42.653초, RSS peak 1837.3 MiB. 유효 t1 r01/r03/r07은 [18.865, 13.184, 24.089]초, 중앙값 18.865초, 범위 13.184–24.089초.
- 대조: 원본 `_raw/.../result.json`과 표준 JSON stage·elapsed 값 일치. 이전 r04–r06 실패 로그는 그대로 보존.
- 대시보드: 생성기를 현재 64개 결과로 재생성하고, A5 r02 load gate 제외 메모를 반영. 문자열 검사 PASS, 화면 시각 검토는 미실시. Z1은 정확도·우선순위 결정 후 최종 갱신 대기.
- 확인 메모: HTML assertion이 처음에 표시 형식을 `run 7`로 가정해 실패했지만, 실제 표기는 `r07`이다. 조건을 고쳐 결과 포함·gate 경고·요약 문자열 검증을 다시 통과했다.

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

## 2026-11-24 22:20 B1.1 · W3(변환자+정확도 감사자) · done (정적 QDQ 제안 기준 통과, 경계 근접)
- 한 일: ONNX 내보내기(fp32 119 MiB), 동적 int8(30 MiB), 정적 QDQ per-channel(30 MiB, calib-list 200개). 검증 재확인: JSON 3개 PASS
- 핵심(JSON, 슬라이딩 윈도 885개, FP32 대비): 정적 QDQ 상관 0.9990 / MAE 0.0071 / p95|Δ| 0.0263 / 0.5 뒤집힘 7개(0.79%) — 통과. 동적 상관 0.9968 / MAE 0.0246 / 뒤집힘 25개(2.82%) — 탈락. ONNX fp32는 FP32와 완전 일치
- FP32 재현: arm64 대 Docker amd64 기준선 서브클립 57개 Pearson 0.9983, MAE 0.0150(플랫폼 노이즈가 MAE 기준 0.02에 근접)
- 이상/주의: 브리프의 '약 900개'와 달리 공식 sample_windows 경로는 57개 → 슬라이딩 885개를 주 평가로 사용(윈도가 겹쳐 부트스트랩 구간 낙관적). 정적 뒤집힘 0.79%는 한계 1%에 근접. OpenVINO/NNCF 미시도. 레이블 없는 영상이라 AUC·recall 미평가
- 후속: 측정 요청 B1.2를 queue/B1.2-static-qdq-pc.json로 대신 등록. fusion은 torch 경로라 ONNX 추론 래퍼 필요(W1 하네스)
- 참고: W3가 '자체 백그라운드 작업 대기 중' 상태로 알림 — 잔여 프로세스 없음 확인(ps)

## 2026-11-24 23:25 A0(run1) · W1(계측자) · needs-user
- 한 일: load 대기(14.0→3.0) 후 A0 run1 성공(results/A0-fp32-pilot-5min-r01.json, 검증 PASS). 1차 실패 원인: /app/speech/work tmpfs가 볼륨의 Whisper 가중치를 가려 다운로드 시도→--network none에서 차단 → 해당 경로를 볼륨 ro 마운트로 수정(fusion/ 미수정, RUN-RECIPE.md 기록, 실패 로그 _raw/…-failed1 보존)
- 수치(기준선 대비): elapsed 543.7s vs 351.3s(+55%), scene_split 233.7 vs 112.75(+107%), video_score 271.3 vs 205.0(+32%), speech 118.0 vs 136.6(-14%), audio_events 25.1 vs 17.7(+42%), peak 3845 vs 4535 MiB
- 이상(가설, 미검증): 에뮬레이션 속도 차이, scene_split 초반 13~80s CPU 거의 0, 타 컨테이너 간섭, 실행 중 load 미기록. 규칙 8(±20% 초과)로 중단
- 요청: run2·3·A1·A2를 편차 감수하고 진행할지 / 기준선 환경 확인 후 재측정할지

## 2026-11-24 23:35 B3.1 · W5(변환자+정확도 감사자) · done (판정 미결)
- 한 일: 로컬 가중치(yamnet-1, 다운로드 없음)로 tf2onnx fp32(15.3 MiB) → ORT 동적 int8(4.75 MiB). 검증 재확인: JSON 2개 PASS
- FP32 재현: 패치 624개 기준선과 일치(점수 |Δ| 평균 1.8e-6, 라벨 일치 100%)
- int8(JSON): E4 5개 클래스 |Δ| 평균 0.0030(95% 0.0025~0.0036, 최대 0.321), top-1 일치 92.1%, top-5 집합 일치 34.3%, 게이트(0.3) 뒤집힘 9/624=1.44%, 양성 11→8
- 판정(제안 기준): 평균 ≤0.02 통과 / 뒤집힘 ≤1% 불통과. 양성 11개뿐이라 불확실
- 이상: tf2onnx가 macOS TF 2.20에서 grappler 교착(2회) → 가상 CPU cluster 우회(convert_onnx.py). 락 때문에 대기, 락 재획득과 겹친 변환 1회 kill(자기 프로세스)
- 주의(조정자): W5의 TF 설치·변환이 A0 run1 측정 시간대(약 23:05~23:25)와 겹쳤을 수 있음. W5는 락 존재 시 CPU 작업을 피했다고 보고하나 설치·import 부하는 미확인 → A0 +55% 편차의 교란 후보로 추가

## 2026-11-25 14:30 A0 run2·3 · W1(Wave2b) · done (요약 문서 미작성)
- 결과(JSON, 모두 검증 PASS): elapsed r01 543.7 / r02 615.2 / r03 536.5초(기준선 351.3). scene_split 233.7 / 226.2 / 229.8초(기준선 112.75) — **3회 모두 약 2배로 일정**(편차 ±2%) → 노이즈가 아니라 기준선과의 하네스·환경 차이 가능성. video_score 271.3 / 336.2 / 272.0(기준선 205.0), speech 118.0 / 221.4 / 132.5(기준선 136.6), cgroup peak 3845 / 3875 / 4414 MiB(기준선 4535)
- 사용자가 W1을 중단(08:4x, run2 진행 중 표시)했으나 run2·run3 모두 rc=0으로 완료됨(wait.log 08:44, 08:53). load.log 존재
- 조정자 결정(사용자 '마저 진행' 지시): 허용 기준을 권장안으로 작업 채택(config.json acceptance_proposed, 사용자 미확정). CLIP은 c2만 측정
- 다음: W1c — A0-summary.md, scene_split 2배 원인 격리(A1·A2), 이후 측정 큐

## 2026-11-25 14:50 P3 갱신 · W2 · done
- 허용 기준을 config.json acceptance_proposed에서 읽음(미확정 배지), A0 3회 묶음(scene_split 중앙 229.8초 = 기준선 ×2.04), 정확도 탭 3종, 환경 배지, 결과 18개 포함. 키 매핑은 dashboard/done-update.md(flip_at_0.5는 건수라 flip_rate로 판정 등)
- 이상: A0 run2 video_score 336.2초(다른 run 271~272초). 시각 확인 미실시

## 2026-11-25 W1c 완료 (조정자 확인)
- #47 원인: `--network none`에서 HF 허브 조회 재시도 ~70s. `HF_HUB_OFFLINE=1`/`TRANSFORMERS_OFFLINE=1`을 run_pipeline 기본 env에 추가. A0 r01~03은 속도 기준에서 제외, A0b(421.5s, 기준선 +20%)를 새 기준으로 사용. 잔차 scene_split +33~49% 미확인.
- 다음: W1d(A3~A5, 호스트 네이티브 ONNX 단독 비교 B1.2/B2.2/B3.2, A0b 반복). 컨테이너 내 ONNX 파이프라인(Bx.3)은 이미지에 onnxruntime 없음 → 사용자 승인 전까지 보류.

## 2026-11-27 잔여 작업 재감사 · Conductor · needs-user
- 범위: 현재 작업 트리에서 선행 가능한 미완료 항목과 상태표의 구현 일치 여부 확인.
- 확인: `dashboard/build_dashboard.py`는 `config.json`의 `acceptance_proposed`를 읽어 판정하고 미확정 배지를 출력한다. P3 완료 기록과 `dashboard/done-update.md`에도 구현이 남아 있다.
- 상태 정정: `status.md`의 P3 게이트가 과거 하드코딩 결함을 현재 미완료처럼 표시하고 있어 수정했다. 기준의 확정 자체는 여전히 사용자 결정 사항이며, config의 `confirmed=false`와 일치한다.
- 다음 선행 게이트: G1 우선순위(디코딩 병목 조사 우선 또는 계획된 양자화 runtime 우선), G2 정확도 기준·독립 label split·CLIP FP32 재현 기준. 이 결정 전에는 Bx.2 runtime 및 Fusion 통합을 시작하지 않는다.
- 미실시: 추가 양자화 runtime은 위 판정 대상과 Linux x86 호스트 조건이 해결되지 않아 실행하지 않음. 현재 가능한 A0b/A3–A5 증거 감사와 dashboard 갱신은 완료되어 추가 독립 실험은 확인되지 않음.

## 2026-11-27 B1.1 S3 뒤집힘 분석 · 정확도 감사자 · done
- 범위: `subclip_scores.npz` 읽기 전용 조회. 모델 추론이나 점수 재생성 없음.
- 결과: static QDQ 뒤집힘 7개 모두 FP32 음성→후보 양성이고, FP32 또는 후보 점수가 0.45–0.55 경계 구간에 있다. 위치는 21.33, 22.67, 126.67, 130.00, 134.33, 161.33, 285.33초.
- 평가 차이: dense 겹침 윈도 7/885=0.79%; 공식 집합은 56개 중 1개=1.79% (기준 JSON의 `official_57` 실제 n=56). 공식 subset에서 제안된 1% 기준을 넘으므로 정확도 최종 판정은 hold.
- 산출물: `docs/reports/261127-02-r2plus1d-flip-analysis.md`에 표와 분포 기록. B1.2–4 및 B3.2–4 상태를 사용자 gate 대기로 조정.
- 대시보드: 64개 결과로 재생성해 B1.2–4/B3.2–4 `needs-user` 상태 반영.
- 다음: G1 우선순위와 G2 기준·독립 label split 결정을 기다린 뒤 통과 후보만 runtime으로 진행.

## 2026-11-27 A2 코드 경로 재검토 · 성능·메모리 분석가 · needs-user
- 근거: `A2-summary.md`, A1 video_score JSON, `fusion/visual.py` 읽기 전용 대조.
- 확인: 57개 subclip × 16개 frame index로 912회 seek/read 요청. A2 중앙 seek/read 108.57초/183.8초 단계(59.1%), 전처리 2.26초, 추론 약 68–70초. scene_split은 입력을 별도 VideoCapture로 디코드하며 재사용 절감량은 미측정.
- 정량 시사점: 모델 추론만 제거해도 현재 video_score 단계의 최대 약 38% 절감이며, 25% 이득을 만들려면 추론 부분을 대략 2/3 이상 줄여야 한다(모델 로드/초기화 제외 단순 계산).
- 권고: quant runtime 전에 동일 프레임 tensor를 유지한 decoder 전략 비교(per-frame seek 대 순차 디코드/선택 frame 재사용)를 분리 측정. 우선순위 선택은 사용자 결정 전이며 실행은 하지 않았다.
- 현황: A6 remains `needs-user`; 디코더/양자화 runtime 우선 선택과 G2 정확도 gate 미결.

## 2026-11-27 RWF-2000 라벨 평가 · 실험 수행자 → 정확도 감사자 → 기록관 · done
- 지시: 사용자가 남아 있는 RWF-2000 자료를 라벨 평가에 사용하도록 결정.
- 프로토콜: 공식 held-out val 400개(violent/non-violent 각 200), 고정 threshold 0.5, ONNX FP32/dynamic int8/static QDQ 후보 동시 입력, threshold tuning 없음. manifest+labels SHA-256 `0f840c27f864d1abe8f9a0c68dc32078d61f6bfc65620e51eb3ca2ce2eb5ed61`.
- 실행: 전 영상 처리, 디코딩 실패 0. 후보 모델 hash·환경·400개 점수는 `docs/reports/261127-03-r2plus1d-rwf2000-official-val-once.json`; 진행 로그는 같은 이름의 `.progress.jsonl`; 평가 도구는 `quant-r2plus1d/evaluate_rwf_official_val.py`.
- 결과: FP32 accuracy/AUC 0.8575/0.93695; dynamic 0.8550/0.93783, FP32 대비 Pearson 0.99925·MAE 0.00700·flip 5/400 (1.25%); static QDQ 0.8575/0.93554, Pearson 0.99962·MAE 0.00505·flip 0/400. 상세 지표는 `docs/reports/261127-04-r2plus1d-rwf-label-evaluation.md`와 accuracy JSON 세 건.
- 판정: 현재 제안 기준의 RWF score-preservation gate는 static 통과, dynamic flip 초과. threshold 0.5에서 static/FP32 violent recall은 74%; 과거 recall 90%는 사용자 미확정 제안 목표다. 이번 official val은 재튜닝에 재사용하지 않는다.
- 검증/실패: 실행 전 학습 split 샘플로 OpenCV/ORT 전처리 smoke 성공. 첫 공식 실행은 sys.path 설정 오류로 영상 읽기 전 종료, 수정 후 전체 실행 성공. PyAV 미설치 오류는 OpenCV 기반 기존 Fusion 경로로 우회했고 패키지 설치는 하지 않았다.
- 후속 gate: G2의 정확도 기준 확정과 G1의 디코더 우선 vs 양자화 runtime 우선 선택이 필요하다. CLIP/YAMNet task label, Linux x86 runtime 호스트도 별도 미완료. 대시보드에는 RWF 3행을 더해 재생성한다.

## 2026-11-27 로컬 후속 실험 배치 · Experiment Runner → Recorder · done
- 지시: 겹치지 않는 제안 실험을 로컬에서 수행하고 진행 상태·dashboard를 계속 연결. CPU 경쟁 방지를 위해 백그라운드 큐에서 직렬 실행; 시작 load `<6` gate를 대기하며 적용.
- A7: video_score의 frame별 seek vs 순차 decode 1쌍. 57 subclip 점수 완전 일치, seek 54.44s·순차 27.10s. ARM64 단일 파일럿이며 Linux x86 결론 아님.
- B1.2: local ARM64에서 Torch FP32 53.09s/RSS 1074.7MiB, ONNX FP32 60.68s/939.5MiB, static QDQ 45.45s/746.1MiB 각 1회. Static의 RSS 감소 신호는 있으나 1회이며 run 중 load 변동이 있어 25% 도입 gate 판정으로 사용하지 않음.
- B2.0: fight-30s CLIP FP32 3개 fresh process 모두 14 cuts(15 shots), 컷 시각 일치. 기존 12 cuts(13 shots)와의 차이는 랜덤 반복 변동이 아니라 현재 환경에서 재현됨. 플랫폼/decoder/runtime 원인 분리 필요.
- 기록 연결: `docs/reports/261127-05-local-quantization-batch-progress.json` → `status.md` → `dashboard.html`; 결과와 제한은 `docs/reports/261127-05-local-quantization-batch.md`.
- 계측 보완점: collector의 `host_load_1m`은 현재 실행 후 표본을 저장했고 시작 load 값은 보존하지 못했다. 성능 판정용 3회 측정 전에 시작 load capture를 수정한다. 현 결과는 exploratory only.
- 제외: YAMNet 59-clip 자료는 AI 임시 라벨이라 새 독립 accuracy 판정에 쓰지 않음. RWF official 400은 이미 1회 소비되어 threshold tuning에 재사용하지 않음. Linux x86 및 Fusion 통합은 미실시.
# 최신 연결 (2026-11-28)

- 현재 Fusion 코드와 제안 backend 결합, A/B 실험의 상황·수치·해석·남은 gate를 [`docs/reports/261128-01-quantization-integration-and-experiment-history.md`](../../docs/reports/261128-01-quantization-integration-and-experiment-history.md)에 재구성했다.
- 대시보드에는 전체 현재/제안 흐름의 Mermaid와 후보별 아키텍처가 있다. Fusion runtime은 기존 경로이며 실제 적용은 기준 확정 및 Linux x86 gate 뒤다.
