# 공통 지시 (모든 워커가 먼저 읽는다)

저장소: `/Users/dgsw19/Documents/USER-Charlotte-Code/Merge-simpson` (SceneSpect Fusion). 브랜치 `experiment/#45-fusion-quantization` — **전환·worktree 생성 금지.** 한국어로 기록한다.

배경: Fusion(영상 점수화 R(2+1)D-18, 장면 분할 CLIP ViT-B/32+HSV, 음성 Whisper medium int8, 음향 YAMNet)의 CPU 병목을 양자화로 줄일 수 있는지 모듈별로 격리 실험한다. 5분 영상 FP32 기준선: 총 worker 356.7초, 장면 분할 112.8초, 영상 점수화 205.0초, 음향 17.7초, 최고 메모리 약 4.4 GiB.

먼저 읽을 것(이 순서, 필요한 부분만):
1. `tools/261124-02-quantization-experiments/261124-06-parallel-orchestration.md` — 경로 소유권·환경·측정 락·금지 사항. **반드시 준수.**
2. `tools/261124-02-quantization-experiments/261124-03-experiment-overview.md` — 데이터·환경.
3. `docs/plans/261124-02-quantization-experiment-order.md` — 실험 정의(A0–C3).
4. 자기 브리프(`briefs/W?-*.md`), `schema/result.schema.json`, `config.json`.

절대 규칙
- 자기 소유 경로 밖에 쓰지 않는다. `status.md`·`handoff-log.md`·`config.json`·`schema/`·`briefs/`는 읽기 전용.
- `git add/commit/checkout/switch/stash/reset/clean` 금지.
- `fusion/`, `shot_split/`, `audio_events/`, `speech/` 수정 금지.
- RWF-2000 `val/`·test로 설정·임계값·보정을 고르지 않는다(#16). 보정은 `calib-list.txt`만. 평가 입력(`pilot-5min`, `fight-30s`)으로 보정 금지.
- `docs/reports/261124-03-cpu-1gb-full/`, 기준선 `261124-02-pilot-5min/`은 읽기 전용(03은 W2·W3·W4 읽지 않음).
- 설치는 자기 venv 안에서만, 목록 기록. 가중치·데이터 다운로드, Docker 이미지 변경, 시스템 전역 설치 금지.
- 속도·메모리 측정(시간 지표)은 W1 하네스만 한다. 다른 워커는 시간 수치를 결론으로 쓰지 않는다.
- 막히면(3회 연속 실패, 승인 필요, 문서와 데이터 충돌) 추측하지 말고 멈춰 보고한다. 실패는 지우지 않고 `done.md`에 남긴다.
- 숫자는 만든 JSON에서만 인용한다. 검증하지 않은 것을 완료라고 쓰지 않는다.

완료 시: 자기 폴더에 `done.md`(한 일, 산출물 경로, 핵심 수치 3개 이내, 실패·이상, 조정자에게 요청, 사용자 확인 필요)를 쓰고, 최종 응답은 15줄 이내.
