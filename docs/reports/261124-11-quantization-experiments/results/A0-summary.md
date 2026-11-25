# A0 FP32 재현 요약 (사실만)

출처: `A0-fp32-baseline-import.json`(기준선 `261124-02-pilot-5min/summary.json` 변환), `A0-fp32-pilot-5min-r01~r03.json`. 입력 pilot-5min, CPU 한도 4, 이미지 `fusion-api:local`(linux/amd64, 호스트 arm64 Docker Desktop). 시간은 `fusion.run` 범위 초.

| 단계 | 기준선 | r01 | r02 | r03 | 중앙값 | 범위 | 중앙값/기준선 |
|---|---:|---:|---:|---:|---:|---|---:|
| scene_split | 112.8 | 233.7 | 226.2 | 229.8 | 229.8 | 226.2–233.7 | 2.04x |
| audio_extract | 1.5 | 2.2 | 4.3 | 2.5 | 2.5 | 2.2–4.3 | 1.71x |
| speech_transcription (video_score와 동시) | 136.6 | 118.0 | 221.4 | 132.5 | 132.5 | 118.0–221.4 | 0.97x |
| video_score (speech와 동시) | 205.0 | 271.3 | 336.2 | 272.0 | 272.0 | 271.3–336.2 | 1.33x |
| audio_events | 17.7 | 25.1 | 26.1 | 18.2 | 25.1 | 18.2–26.1 | 1.42x |
| **elapsed 합계** | 351.3 | 543.7 | 615.2 | 536.5 | 543.7 | 536.5–615.2 | 1.55x |

- 컨테이너 전체 벽시계(`wall_s`): r01 552.8, r02 623.9, r03 545.3 (기준선 worker 356.7).
- cgroup peak(MiB, docker stats 1초 샘플 최댓값): 기준선 4535, r01 3845, r02 3875, r03 4414.
- load(1분): 시작 시점 r01 4.43, r02 4.34, r03 5.00. 실행 중 load는 기록하지 않았다(Wave 2c 이후 실행은 10초 간격 `load.log`). 기준선은 load 기록 없음.
- cpu_series(docker stats): scene_split 구간에서 세 번 모두 시작 후 약 14~25초부터 약 80~92초까지 CPU 약 0%가 약 30개 샘플(약 66초) 이어진 뒤 약 330~395%로 올라간다. 기준선은 scene_split 평균 CPU 333%(계획서 §1).
- 컨테이너 로그: 세 번 모두 `Retrying in …s [Retry n/5]` 15줄(5회씩 3묶음, 합 1+2+4+8+8=23초 × 3 = 69초), 원인 문구는 `huggingface.co` 이름 해석 실패(`--network none`).
- 가장 큰 변동: r02 speech 221초·video_score 336초(r01·r03 대비 +70~85%/+24%). 시작 load는 r01·r03과 비슷(4.3~5.0).
