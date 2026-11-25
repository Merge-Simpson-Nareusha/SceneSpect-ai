# W1 Wave 2c 완료 (이슈 #47)

## 한 일
- A0 3회 요약: `results/A0-summary.md`(사실만).
- scene_split 2배 원인 격리: `results/SCENE-SPLIT-ISOLATION.md`, 결과 JSON `A2-iso-c0..c4-*`(C0·C1·C2·C3 2회, C4 1회).
- 수정: `harness/run_pipeline.py` 기본 env에 `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`; `--wrap/--env/--video-mode/--cache-mode/--network/--no-hardening/--module` 옵션, 10초 간격 `load.log` 추가. 기록은 `RUN-RECIPE.md` 끝.
- 새 파일: `harness/wrap_scene_split.py`, `harness/wrap_module.py`, `harness/iso_matrix.sh`.
- A0b 1회(`A0b-fp32-pilot-5min-r01.json`), A1 4모듈×3회(`A1-fp32-*`), A2 decode 3회(`A2-decode-scene_split-*`), `A1-summary.md`, `A2-summary.md`. 전 JSON 스키마 검증 PASS.

## 핵심 수치 (JSON 기준)
1. 원인: `--network none`에서 HF 허브 재시도 대기 약 70초(CLIP 로드 70.6→0.7~1.3초). scene_split 227.2/220.4 → 151.5/168.5초.
2. A0b 전체 421.5초 = 기준선 351.3의 +20.0%(경계). scene_split 153.4초는 기준선 112.8초 +36%로 ±20% 밖.
3. 단독 FP32 단계 시간(중앙값): scene_split 172.5, video_score 183.8, speech 47.3, audio_events 10.9초.
4. 단독 RSS 피크: Whisper 3546, YAMNet 1847, R(2+1)D 1363, CLIP 1258 MiB(import 기본 약 600 포함).
5. A2: video_score 디코딩(시크+읽기)이 단계의 59%(부차적 아님), scene_split 디코딩·전처리 16%, speech·audio_events 단계 내 wav 입출력 0.5% 이하.

## 이상 / 미확인
- 격리 변수 ②영상 tmpfs ③HF 캐시 tmpfs ④hardening·bridge ⑤스레드 env는 영향 없음(⑤는 inspect 비교와 torch_threads=4). 허브 수정 후에도 scene_split +33~49%(CLIP 임베딩 113~153초) 원인은 미확인(호스트 load 3~7 간섭 가능성, 기준선 당시 호스트 상태 기록 없음).
- A0 r01~r03(수정 전)은 허브 대기를 포함하므로 속도 비교 기준에서 제외 권장. 새 A0 기준은 A0b 1회뿐(3회 아님).
- YAMNet 단독 10.9초 대 파이프라인 안 18~26초 차이는 원인 미확인. 단독 Whisper 47초 대 파이프라인 92~221초는 동시 실행 영향 후보(A3).
- 실행 중 load는 매번 3~7로 6을 넘기도 함(시작 시점에만 <6 확인). 일부 run 시작 load 6.19(A1 scene_split r01).

## 조정자에게 요청 / 사용자 확인
- A0b를 기준으로 쓸지, 3회 반복(약 22분)을 추가할지 판단 요청. 기준선과 +20~36% 차이는 `local-amd64`(Docker Desktop arm64 에뮬레이션)와 기준선 당시 실행 환경 차이로 추정(미확인) — 확인 필요 시 사용자에게 기준선 당시 환경 질의.
- 다음 측정 권장 설정: `run_pipeline.py` 기본값(오프라인 env 포함, 바인드 마운트, hardening 유지, `--network none`), 시작 load<6, 측정 락, `load.log` 확인.
