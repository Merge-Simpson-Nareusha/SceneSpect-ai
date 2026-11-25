# 기준선 재현 레시피 (W1, Wave 1 작성 — 미실행)

## 기준선이 쓴 설정 (근거)
- `docs/reports/261124-02-pilot-5min/summary.json`: `cpu_limit` 4, `host_cpu_cores` 10, `cpu_samples`(t, cpu_percent, mem; 약 2초 간격 `docker stats` 방식), `performance.stages`(fusion.run 내부 시간).
- `compose.yaml` worker: `cpus: 4`, `OMP/MKL/OPENBLAS/TF_NUM_INTRAOP_THREADS=4`, `TF_NUM_INTEROP_THREADS=1`, `WHISPER_DEVICE=cpu`, `WHISPER_COMPUTE_TYPE=int8`, `platform: linux/amd64`, `cap_drop ALL`, `no-new-privileges`, 모델 `./models`→`/models:ro`(`.env`의 `FUSION_MODEL_DIR=./gpu-bundle/multimodal-fusion/models`), `model-cache` 볼륨→`/cache`·`/app/speech/work`.
- `.env`: `FUSION_REQUIRE_CUDA=0`. `compose.gpu.yaml`은 `gpus: all`·`FUSION_REQUIRE_CUDA=1`만 추가하므로 CPU 측정에서 제외한다.
- 실행 중 `merge-simpson-worker-1` 컨테이너 inspect(읽기)로 위 env와 `NanoCpus=4e9`, 메모리 제한 없음(0) 확인. 워커는 `python -m fusion.run <video> --ckpt … --out … --work …`를 서브프로세스로 호출(`fusion/worker.py`).

## 재현 명령 (`run_pipeline.py`가 조립; 프로젝트명 `quant45`, 컨테이너 `quant45-*`, 포트 없음, `--network none`)
```
docker run --rm --name quant45-a0-pilot-5min-r01 --label com.docker.compose.project=quant45 \
  --platform linux/amd64 --cpus=4 --cap-drop ALL --security-opt no-new-privileges:true --network none \
  -e OMP_NUM_THREADS=4 -e MKL_NUM_THREADS=4 -e OPENBLAS_NUM_THREADS=4 -e TF_NUM_INTRAOP_THREADS=4 -e TF_NUM_INTEROP_THREADS=1 \
  -e FUSION_REQUIRE_CUDA=0 -e WHISPER_DEVICE=cpu -e WHISPER_COMPUTE_TYPE=int8 -e HF_HOME=/cache/huggingface -e TFHUB_CACHE_DIR=/cache/tfhub \
  -v <repo>/gpu-bundle/multimodal-fusion/models:/models:ro -v merge-simpson_model-cache:/cache:ro \
  -v merge-simpson_model-cache:/app/speech/work:ro --tmpfs /work:size=3g,uid=10001 \
  -v <repo>/data/261124-01-cpu-1gb/pilot-5min.mp4:/input/video.mp4:ro -v <results>/_raw/<id>:/out \
  fusion-api:local python -m fusion.run /input/video.mp4 --ckpt /models/r2plus1d18/best_randomsplit.pt --out /out/result.json --work /work
```
측정은 `python tools/261124-02-quantization-experiments/harness/run_pipeline.py --exp-id A0 --input pilot-5min` (락 획득 → 실행 → 결과 JSON → 검증 → 락 해제).

## 미확인 (추측하지 않음)
- 기준선 당시의 캐시 상태(cold/warm)와 Whisper·CLIP·YAMNet 가중치가 `merge-simpson_model-cache` 볼륨에 이미 있는지. `/cache:ro` + `--network none`로 실행 시 가중치 누락이면 실패한다(다운로드 금지 규칙). 실패 시 조정자에게 보고.
- `/cache`를 읽기 전용으로 마운트해도 HF/TF가 캐시 쓰기를 시도하지 않는지(미시험). `/app/speech/work`를 tmpfs로 대체해도 Whisper가 동작하는지(미시험).
- 기준선 당시 `fusion-api:local` 이미지 ID·git 커밋·load average(기록 없음). 현재 이미지 ID는 `sha256:33b7a7fd…`.
- 기준선 실행 방식(compose API 업로드→워커 vs 직접 `fusion.run`). 기준선 `elapsed_ms`는 `fusion.run` 범위, 하네스도 같은 범위를 `elapsed_s`로 쓰고 컨테이너 전체 벽시계는 `wall_s`로 별도 기록한다.
- 호스트 외부 프로세스 간섭: 측정 락은 하네스끼리만 직렬화한다(다른 세션·컨테이너는 못 막음). 결과 `notes`에 load·`docker ps`를 남긴다.
- `rss_peak_mib`: 수집하지 않음(`cgroup_peak_mib`=docker stats 1초 샘플 최댓값).

## 수정 기록 (Wave 2, A0 run1 첫 실패)
- `/app/speech/work`를 tmpfs로 덮으면 Whisper가 `WORK/models`(볼륨의 `/cache/models`, 약 1.5G)를 못 찾아 hub 다운로드를 시도, `--network none`이라 실패(rc=1, `_raw/A0-fp32-pilot-5min-r01/container.log`). 같은 볼륨을 `/app/speech/work:ro`로 마운트하도록 수정(다운로드 없음). `fusion/` 미수정.

## 수정 기록 (Wave 2c, 이슈 #47: scene_split 2배)
- 원인: `--network none`에서 CLIP(`CLIPProcessor.from_pretrained`)이 HF 허브 조회 → 이름 해석 실패 → 재시도 5회(1+2+4+8+8초)×3묶음 ≈ 69~70초 대기(CPU 0%). A0 r01~r03의 scene_split 구간 앞쪽 약 66초 CPU 0과 일치.
- 수정: `run_pipeline.py`가 `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`을 기본으로 전달(캐시만 사용, 다운로드 없음). 이후 A0b·A1·A2는 모두 이 설정.
- 추가 옵션(격리·단독 측정용): `--module`, `--wrap <harness/NAME.py>`(`fusion.run` 대신 래퍼 실행, `/harness:ro` 마운트), `--env K=V`, `--video-mode bind|copy`, `--cache-mode ro|tmpfs`, `--network`, `--no-hardening`. 측정 중 10초 간격 `load.log`(호스트 load 1/5/15분)를 `_raw/<id>/`에 기록.
- 래퍼: `wrap_scene_split.py`(CLIP 로드/임베딩/디코딩/정밀탐색 분리, `--mode decode`는 모델 없이 디코딩만), `wrap_module.py`(video_score·speech_transcription·audio_events 단독: cold 로드→처리→warm 로드, 하위 항목 시간, RSS 피크). `iso_matrix.sh`는 실행 전 1분 load<6 대기·쿨다운 30초로 직렬 반복.
- 미해결: 수정 후에도 scene_split이 기준선보다 +33~49% 길다(CLIP 임베딩 구간). 상세는 `results/SCENE-SPLIT-ISOLATION.md`.
