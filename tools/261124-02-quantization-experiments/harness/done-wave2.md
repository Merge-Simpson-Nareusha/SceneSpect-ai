# W1 Wave 2 중단 보고 (A0 run1 후 규칙 8 발동, A1·A2 미실행)

## 한 일
- load 대기: 22:57 14.0 → 23:05 3.0 (`runs/quantization/envs/W1/wait.log`), 23:05 이후 측정.
- A0 run1 1차: 실패(rc=1). 원인 = `/app/speech/work` tmpfs가 볼륨의 `/cache/models`(Whisper 가중치)를 가림 → hub 다운로드 시도, `--network none`으로 차단. 로그 보존: `docs/reports/261124-11-quantization-experiments/results/_raw/A0-fp32-pilot-5min-r01-failed1/`.
- 수정: `run_pipeline.py`가 볼륨을 `/app/speech/work:ro`로 마운트(기존 compose와 동일 위치, 다운로드 없음, `fusion/` 미수정). RUN-RECIPE.md에 기록. `/cache:ro`, `--network none`, `/work` tmpfs, `/out` 쓰기는 2차에서 모두 동작 확인.
- A0 run1 2차: 성공, `results/A0-fp32-pilot-5min-r01.json` (검증 PASS), 시작 load1=4.43.

## 핵심 수치 (JSON 기준, 기준선=A0-fp32-baseline-import.json)
- elapsed 543.7s vs 351.3s (+55%), wall 552.8s
- scene_split 233.7 vs 112.75 (+107%), video_score 271.3 vs 205.0 (+32%), speech 118.0 vs 136.6 (-14%), audio_events 25.1 vs 17.7 (+42%)
- cgroup_peak 3845 MiB vs 4535 MiB

## 이상 / 가설 (미검증)
- 이미지 linux/amd64, 호스트 arm64 → 에뮬레이션(Rosetta/QEMU) 속도가 기준선 실행 환경과 달랐을 가능성(기준선 env 표기 `local-amd64`, 실제 미확인).
- scene_split 초반 13~80s 구간 cpu_series가 거의 0: 읽기전용 볼륨/에뮬레이션 상 I/O 대기 또는 CLIP 로드 지연 가능성. 호스트에 다른 컨테이너(server-*, merge-simpson-*)가 상시 가동 중이라 간섭 가능.
- 측정 중 load는 시작 시점만 기록(4.43), 실행 중 load 미기록.

## 미실행
- A0 run2·3, A1, A2 (결과가 기준선과 크게 달라 중단). A3~A5·ONNX 래퍼는 범위 밖, 현황은 DESIGN-A1-A5.md 그대로(설계만).

## 조정자에게 요청
- 이 편차를 감수하고 A0 run2·3 및 A1·A2를 계속할지, 기준선 환경(에뮬레이션 여부) 확인 후 재측정할지 판단 요청. 측정 락 해제 확인됨(`runs/quantization/measure.lock` 없음).
