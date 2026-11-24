# A1–A5 래퍼 설계 (Wave 2 구현 대상, `fusion/` 수정 금지)

공통: `run_pipeline.py`의 락·컨테이너·샘플러·검증을 재사용하되, 컨테이너 명령만 `python -m fusion.run` 대신 `python /harness/wrap_<name>.py ...`로 바꾼다(`harness/`를 `/harness:ro`로 마운트, `PYTHONPATH=/app`이라 `fusion`을 import만 하고 수정하지 않는다). 래퍼는 단계별 `time.perf_counter`를 직접 재서 `/out/result.json`에 `{"performance": {"elapsed_ms", "stages"}}` 형식으로 쓴다 → 후처리는 기존 코드와 동일. `run_pipeline.py`에 `--cmd` 옵션 추가(Wave 2).

- **A1 단독 모듈 호출** (`module` = scene_split | video_score | speech_transcription | audio_events): 래퍼가 `fusion.run.main`의 해당 단계 함수만 호출한다. scene_split=`shot_split.api.detect(video)`; video_score=`fusion.visual.load_model/score_windows`(윈도우는 기준선 `result.json`의 shots로 `fusion.timeline.shot_windows` 재구성, 분할 시간 제외); speech=`speech.whisper_transcriber.load_model/transcribe_whisper`; audio_events=`audio_events.yamnet`. 모델 로드 시간과 추론 시간을 `stage_s`에 분리 기록. 모듈당 컨테이너 1회(콜드 프로세스), 락 안에서 직렬.
- **A3 동시 vs 단독**: 같은 컨테이너(`--cpus 4`)에서 래퍼가 `fusion.run.run_modalities`와 같은 구조(Whisper를 스레드, video_score를 메인)를 모사해 (a) 동시 (b) 순차 두 구성을 실행, 벽시계·단계별 시간 비교. 구성별로 별도 결과 JSON(`variant`에 `concurrent`/`serial` 표기).
- **A2 스레드 스윕/A4/A5**: `--cpus`와 스레드 env를 CLI 인자로 바꿔 같은 래퍼를 반복. 정확한 정의는 `docs/plans/261124-02-quantization-experiment-order.md`에서 Wave 2 시작 때 다시 확인(Wave 1에서는 미확인).
- 공통 규칙: 실행 사이 쿨다운 30초, 실행마다 load average 기록, 3회 반복 시 `run` 번호만 올림(덮어쓰기 금지), 시간 지표는 이 하네스 결과만 인용.
