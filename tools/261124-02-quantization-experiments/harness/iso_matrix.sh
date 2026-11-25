#!/bin/bash
# 격리 실험 직렬 실행: 각 실행 전 1분 load<6 대기(최대 30분), 실행 후 쿨다운 30초. 사용: iso_matrix.sh "<run_pipeline 인자>" [반복]
# 예: iso_matrix.sh "--exp-id A2 --variant iso-c0 --module scene_split --input pilot-5min --wrap wrap_scene_split" 2
H="$(cd "$(dirname "$0")" && pwd)"
for i in $(seq 1 "${2:-1}"); do
  for w in $(seq 1 15); do
    l=$(uptime | sed 's/.*load averages*: *//' | awk '{print $1}' | tr -d ,)
    awk -v l="$l" 'BEGIN{exit !(l<6)}' && break
    echo "load=$l >= 6, wait"; sleep 120
  done
  awk -v l="$l" 'BEGIN{exit !(l<6)}' || { echo "BLOCKED load=$l"; exit 3; }
  echo "start $(date +%T) load=$l :: $1"
  python3 "$H/run_pipeline.py" $1 || echo "FAILED rc=$?"
  sleep 30
done
