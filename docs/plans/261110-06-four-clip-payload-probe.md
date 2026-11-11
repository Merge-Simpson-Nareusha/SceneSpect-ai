# 261110-06 4개 클립 payload 임시 테스트 (입력 → 출력 payload를 로컬로 받기)

작성일: 2026-11-10 · 상태: **코드·문서만 작성. 서버 업로드·실행은 사용자가 요청할 때 시작한다.**
관련: `docs/handoff/261110-04-audio-visual-gate-decision.md`(게이트), `261106-05-yamnet-eval-run-guide.md`(서버 지침). 4케이스 본 실험 계획은 브랜치 `docs/261110-05-four-case-experiment-plan`의 `261110-05-four-case-gate-experiment-plan.md`다.

## 1. 목적
- 영상 4개가 `fusion.run`을 거쳐 나오는 **payload 전체**(숏, 영상 점수, 음향 패치, 이벤트, 케이스 배정)를 한 파일로 로컬에 받아 눈으로 확인한다.
- 본 실험 전에 입력부터 출력까지 경로가 끊기지 않는지 보는 스모크 성격이다. 성능 결론을 내지 않는다.

## 2. 대상 영상 (확정: 사용자가 QuickTime으로 확인한 4개)
| 클립 | 카테고리 | 폭력 숏/전체(AI 임시 라벨) | 노리는 케이스 |
|---|---|---|---|
| K010 | fight | 21/23 | C1 |
| K016 | combat_sport | 7/10 | C2 |
| K055 | loud_negative | 0/4 | C3 |
| K041 | calm | 0/11 | C4 |
- 케이스는 모델이 실행 후에 정한다. 위 표는 기대일 뿐이다.
- 이 클립 59개는 서버 `data-server-shots/`에 이미 있다. 영상은 다시 올리지 않는다.

## 3. 결정 반영 (2026-11-10 사용자 발화)
- "표본의 크기가 적다면 새로운 표본을 서치해서 수집해오고, 재현을 할 필요는 없어": 표본이 부족하면 **새 영상을 수집**한다(`tools/collect_korean_eval.py`, 본 실험 계획 §4). 기존 59개 실험을 같은 조건으로 **다시 돌려 재현하지 않는다**. 이미 결과가 있는 클립은 `run_probe.py`가 건너뛴다.
- 이 4개 probe의 숏은 약 48개라 케이스당 통계 판단에 쓰지 않는다. 케이스가 비는 칸은 본 실험에서 새 영상으로 채운다.

## 4. 데이터 흐름
`영상(서버) → fusion.run --skip-speech --no-gate → outputs/probe/K0xx.json (4개) → tools/run_probe.py → outputs/probe/payload.json (1개) → 내려받기 → 로컬 python -m fusion.quadrant`
- `--no-gate`: 게이트 보류분까지 `events`에 남겨 payload에서 전체를 본다. 게이트 적용 결과는 `cases`의 C1이 제시 대상과 같다.
- payload 구성: `counts`(케이스별 숏 수), `clips[]`(`clip_id`, `category`, `sha256`, `cases[]`, `result`=fusion.run 원본). `sha256`은 원본 결과 JSON 바이트의 해시다.

## 5. 절차
1. **코드 전달**(서버에 새 기능 반영): 로컬에서 `zip -r probe-code-261110.zip fusion tools/run_probe.py` (수 십 KB, 업로드 한도 10 MB 이내) → 서버 작업 폴더에 올려 풀기. 기존 파일을 덮어쓰기 전에 사용자에게 알린다.
2. **실행**(서버, 설치는 기존 `.venv-eval`을 쓴다):
   `.venv-eval/bin/python tools/run_probe.py --ckpt <best_randomsplit.pt 경로>`
   약 4클립 × 24초 ≈ 2분 예상(기존 평균). `nvidia-smi`로 VRAM 12 GB 이하 확인.
3. **내려받기**: JupyterHub 파일 브라우저에서 `outputs/probe/payload.json` 다운로드(우클릭 → Download). 로그인은 사용자가 한다.
4. **로컬 확인**: `python -m fusion.quadrant payload.json` 으로 숏별 표를 본다. 원본 JSON이 필요하면 `payload.clips[].result`를 쓴다.
5. **무결성**: 서버에서 `sha256sum outputs/probe/K010.json`이 payload의 `clips[0].sha256`과 같은지 대조한다.

## 6. 합격 조건 (스모크)
- 4개 클립 모두 실행 성공, `payload.json`이 로컬에서 열림.
- 모든 숏에 케이스가 배정됨(`decode_failed`·`C0`이 있으면 개수와 이유를 기록).
- 케이스 분포는 판정하지 않고 그대로 기록한다.

## 7. 한계
- 로컬에는 tensorflow·scenedetect·open_clip이 없어 로컬 실행은 하지 않는다(서버에서만 실행).
- `fusion.run` 결과에 `--skip-audio` 여부가 남지 않아 `assign_cases`는 `settings.yamnet`과 `audio_track`으로 음향 실행 여부를 추정한다.
- 라벨은 AI 임시 라벨이며 payload에는 라벨이 들어가지 않는다(정답 비교는 본 실험에서 한다).

## 8. 구현 파일
- `fusion/quadrant.py`: `assign_cases`, `build_payload`, 표 출력(`python -m fusion.quadrant`).
- `tools/run_probe.py`: 4클립 실행(이미 있으면 건너뜀) + payload 생성, `--collect-only`.
- `tests/test_quadrant.py`: 케이스 배정, 경계값, 음향 없음, 컷 밖 패치, payload.
