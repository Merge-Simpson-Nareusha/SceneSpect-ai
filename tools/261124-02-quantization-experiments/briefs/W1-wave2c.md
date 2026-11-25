# W1 Wave 2c (계측자) — A0 요약 + scene_split 2배 원인 격리 + A1·A2

**GOAL:** 이슈 #47을 해소한다. A0 3회의 사실 요약을 쓰고, 기준선 대비 scene_split가 3회 모두 약 2배(113초 → 226~234초)인 원인을 변수 하나씩 격리해 밝히며, A1(모듈 단독)·A2(디코딩·전달 오버헤드)를 측정한다.

읽기: `briefs/00-common.md`, `briefs/W1-wave2.md`, `harness/{done-wave2.md,RUN-RECIPE.md,DESIGN-A1-A5.md,run_pipeline.py}`, 기준선 `docs/reports/261124-02-pilot-5min/summary.json`, `compose.yaml`(실행 중 `merge-simpson-worker-1`은 `docker inspect`로 읽기만). 소유 경로와 금지 사항 동일(`fusion/` 수정·git 변경·기존 컨테이너/이미지/볼륨 수정·다운로드·설치 금지).

관측: A0 r01~r03 scene_split 233.7/226.2/229.8초(일정), video_score 271/336/272, speech 118/221/133, 전체 544/615/537(기준선 351). 시작 load 4~5. r01은 scene_split 초반 13~80초 CPU 거의 0. 일정한 2배이므로 하네스 차이가 의심된다.

작업(순서 고정, 측정은 항상 측정 락, 1분 load < 6일 때만, 실행 중 10초 간격 `load.log` 기록)
1. `results/A0-summary.md`: 3회+기준선 단계별 표, 중앙값·범위, load 요약(사실만).
2. **격리(A2 겸용)**: 기준선 worker 설정(compose의 cpus, 환경변수, 마운트, tmpfs, cap, network)과 `run_pipeline.py`의 차이 표를 만든 뒤, scene_split 단계만 대상으로(전체 파이프라인 대신 `fusion/`을 호출만 하는 래퍼로 장면 분할 단계만 실행) 차이를 한 번에 하나씩 제거해 가며 시간을 측정한다: ① CLIP 모델 로드 시간 vs 프레임 디코딩 vs 추론 분리 계측 ② 영상 마운트 방식(바인드 마운트 vs 컨테이너 내부 복사본) ③ `/cache`·모델 볼륨 읽기 방식 ④ `--cap-drop/--security-opt/--network none` 영향(이들은 CPU 속도와 무관하다고 가정하되 1회로 확인) ⑤ 스레드 env(`OMP_NUM_THREADS` 등)가 기준선 실행과 같은지. 각 조건 2회. 원인이 밝혀지면 `run_pipeline.py`를 고치되(`harness/` 소유 범위) 변경 내용을 RUN-RECIPE.md에 기록하고, 고친 설정으로 A0를 1회 더 측정해 기준선과 ±20% 안인지 확인한다(그러면 새 A0 기준 `A0b`로 표기).
3. **A1**: 모듈 단독 FP32(CLIP+HSV, R(2+1)D, Whisper, YAMNet) 로드(cold/warm)·처리·RSS 피크를 3회, 가능한 한 수정된 설정으로.
4. **A2**: 단계별 디코딩·입출력 시간 대 단계 전체 시간 비율과 "5% 미만이면 부차적" 판정.
5. 자원 한도: 전체 작업 최대 3시간. 막히면(3회 연속 실패, 원인 불명) 지금까지 결과와 미해결 사실로 `blocked` 보고.
6. 결과는 모두 스키마 JSON(`exp_id` A0b/A1/A2) + `results/A1-summary.md`, `results/A2-summary.md`, 원인 격리 표는 `results/SCENE-SPLIT-ISOLATION.md`.

완료: `harness/done-wave2c.md`, 15줄 이내 보고(핵심 수치 5개, 확인된 원인 또는 "미확인", 이상, 다음 측정이 쓸 권장 설정).
