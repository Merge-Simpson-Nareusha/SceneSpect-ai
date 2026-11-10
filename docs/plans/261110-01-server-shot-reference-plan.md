# 서버 숏 분할을 기준으로 통합하는 계획

- 작성일: 2026-11-10
- 결정(사용자, 2026-11-10): 서버 GPU 환경의 숏 분할을 기준으로 삼는다. 근거는 통합 뷰어(`combined.html`)에서 서버 분할과 로컬 분할을 눈으로 비교했을 때 수준 차이가 크지 않다고 판단한 것이다.
- 배경 문서: `docs/troubleshooting/261109-02-shot-split-gpu-cpu-mismatch.md`
- 한계: 어느 패키지 차이(opencv·transformers·torch)가 원인인지는 확정하지 못했다. 이 계획은 원인을 고치는 것이 아니라 **기준을 서버 쪽으로 옮기고 그 기준을 환경 기록과 함께 고정하는 것**이다.

## 1. 원칙

- 숏 타임라인은 영상·소리·텍스트가 공유하는 공통 기준이다(`project-fusion-pipeline-intent`). 기준 `shots.json`과 `fusion.run`의 숏은 **같은 환경**에서 만든다.
- 기준을 만든 환경(장치, torch·transformers·opencv 버전)을 파일로 남긴다. 다음에 어긋나면 환경 차이부터 확인한다.
- 사람이 확정한 라벨은 0개이므로 라벨 이전은 임시 라벨 이전이다. 이전한 숏은 표시를 남겨 구분한다.

## 2. 도메인 범위

### 2-1. 다시 하는 것

| 영역 | 파일·대상 | 할 일 |
|---|---|---|
| 데이터 | `data/korean-eval/shots.json` | 서버에서 `tools/make_shots.py`로 59개 전체를 재생성. 기존에 일치하던 35개는 ±100 ms 안에서 같은지 확인하고, 24개만 새 값으로 바뀌는 것이 정상. |
| 데이터 | `data/korean-eval/labels/K###.json`(24개) | 숏 ID가 바뀐 클립의 라벨을 새 숏으로 옮김(2-3). 나머지 35개는 그대로. |
| 도구 | `tools/make_shots.py` | 환경 기록(장치, torch·transformers·opencv 버전)을 `shots.meta.json`으로 함께 저장. `shots.json` 형식은 바꾸지 않음(읽는 쪽 호환). 기존 "이미 있으면 건너뜀" 규칙 때문에 재생성 옵션(`--force` 또는 새 출력 경로) 필요. |
| 도구 | 새 `tools/remap_labels.py` | 구 숏 구간과 새 숏 구간의 시간 겹침으로 라벨을 이전(2-3). 테스트를 `tests/test_korean_eval_tools.py`에 추가. |
| 검증 | `tools/server_eval_setup.sh`의 `숏 일치` | 지금은 K002 한 개만 비교함. K002는 원래 일치하는 클립이라 이번 불일치를 못 잡았음. 59개 전체(또는 최소 K004 같은 불일치 사례 포함)를 비교하도록 변경. |
| 환경 | `requirements-gpu.txt` | torch·transformers·opencv를 서버 실측 버전으로 고정(torch 2.14.1+cu126, transformers 5.20.2, opencv 5.0.0 — 서버 `pip freeze`로 확정 후). 존재하지 않는 `onnxruntime==1.31.0`도 이 때 바로잡음. |
| 실험 | 서버 전체 재실행 | 59개 전체로 YAMNet 적용/미적용 비교, `ablation.json`, `sweep.json`, `timing.json`, 무결성 확인. 목표는 `skipped_clips` = 0. |
| 문서 | RUN-GUIDE(`docs/plans/261106-05-yamnet-eval-run-guide.md`), 결과 보고서 | 기준 환경이 서버임을 명시. 결과는 35개 → 59개로 갱신. 기존 35개 결과는 과거 기록으로 남기고 지우지 않음. |

### 2-2. 건드리지 않는 것

- `fusion/ablation.py`의 판정 기준(±100 ms, 숏 ID·구간 일치)과 임계값(`threshold` 0.5, `audio_threshold` 0.3).
- 모델 체크포인트, YAMNet 클래스 목록, Whisper(여전히 `--skip-speech`).
- `shot_split/` 알고리즘 자체. 이번 계획은 분할 결과의 기준 환경을 고정하는 것이지 알고리즘 변경이 아니다.

### 2-3. 라벨 이전 방식(기본안)

- 구 숏마다 겹치는 시간이 가장 긴 새 숏으로 라벨을 보낸다. 새 숏 하나에 구 숏 여러 개가 겹치면 겹친 시간이 가장 긴 구 숏의 라벨을 쓰고, 폭력 겹침이 있으면 `[재대응·확인필요]` 메모를 붙임.
- `source`는 `ai-remap`처럼 구분되는 값을 쓰고, 새 `kind`는 구 라벨 값을 따름.
- 이전 결과는 통합 뷰어로 눈으로 훑어 보고, 숏 경계가 바뀐 폭력 숏 위주로 수정.
- 대안: 24개 클립을 프레임으로 다시 AI 라벨링. 비용이 크고 라벨링 기준이 바뀔 수 있어 기본안으로 삼지 않음.

### 2-4. 정지 조건(실행 중 멈추고 보고)

- 서버 재생성 `shots.json`에서 기존 일치 35개 중 하나라도 ±100 ms를 벗어남.
- 재실행 후 `skipped_clips` > 0 또는 `candidates_unchanged` false.
- 라벨 이전에서 숏 ID가 라벨에 없거나 남는 클립이 있음.
- 서버 `pip freeze`가 위 버전과 다르면 고정값부터 다시 확정.

## 3. 단계 순서

1. 서버 `pip freeze`(torch·transformers·opencv·transformers 관련) 저장과 환경 기록 확정.
2. 서버에서 숏 59개 재생성 → 35개 불변 확인 → 로컬로 가져옴(서버 `/files` 화면 읽기, 파일 크기 작음).
3. 로컬에서 `shots.json` 교체, `remap_labels.py`로 24개 라벨 이전 후 뷰어로 검토.
4. 데이터 일치 확인 후 서버에 갱신 자료 업로드(조각 업로드 방식은 기존 RUN-GUIDE 따름).
5. 서버 전체 재실행 → 보고서 작성(RUN-GUIDE §6 형식, 결론 문장 없이 수치·조건·위치만).

## 4. Git 계획

작업 폴더 하나에서 branch를 전환해 진행한다. 새 worktree는 만들지 않는다. 전환 중 미커밋 파일이 충돌하면 stash·삭제하지 않고 보고한다. 현재 작업 폴더에는 이 계획과 무관한 수정(`AGENTS.md`, `workflow/...`)이 있으므로 stage하지 않는다.

| 순서 | branch | 내용 | 커밋 |
|---|---|---|---|
| 1 | `docs/261109-02-shot-split-env-troubleshooting`(있음) | 트러블슈팅 문서 4-4 갱신, 이 계획서 | `docs: 서버 CPU 재실행 결과 반영`, `docs: 서버 기준 숏 통합 계획 추가` |
| 2 | `docs/261109-04-yamnet-ablation-viewer`(있음) | `combined.html`, `shot-env-diff.html` 추가 | `docs: 환경 비교와 통합 뷰어 추가` |
| 3 | `fix/261110-01-server-shot-reference`(새) | 도구·검증·환경 고정(코드·테스트) | `config: GPU 요구 패키지 버전 고정`, `feature: 숏 생성 환경 기록 추가`, `feature: 라벨 이전 도구와 테스트 추가`, `fix: 숏 일치 확인을 전체 클립으로 확대` |
| 4 | `fix/261110-02-server-shot-data`(새, 3번 위에 쌓음) | `shots.json`, `shots.meta.json`, 24개 라벨 | `fix: 서버 기준 숏 재생성`, `fix: 24개 클립 임시 라벨 재대응` |
| 5 | `docs/261110-03-yamnet-rerun-report`(새) | 59개 재실행 결과 보고서, RUN-GUIDE 갱신 | `docs: 59개 클립 YAMNet 비교 결과 기록` |

- 3번은 4번의 선행 작업(도구)이라 먼저 병합한다. 4번은 3번 병합 후 진행하거나 3번 위에 쌓아 PR을 올린다.
- 병합 순서는 1 → 2 → 3 → 4 → 5. PR 대상 base(`main` 또는 현재 통합 branch)는 병합 전 `git merge-base`로 확인한다.
- 커밋 메시지는 제목 한 줄과 변경 파일별 개조식. 서버 `outputs/`·영상 원본·`runs/`는 커밋하지 않는다.
- push와 PR 생성은 사용자가 요청할 때만 한다.

## 5. 남은 위험

- 원인(opencv·transformers·torch 중 무엇)을 모르는 채 기준을 서버로 옮긴다. 서버 환경이 나중에 바뀌면 같은 불일치가 다시 생길 수 있어 환경 기록과 전체 `숏 일치` 확인으로 막는다.
- 로컬 Mac에서 개발·테스트한 숏은 서버 기준과 다를 수 있다. 로컬 결과는 참고용으로만 쓴다.
- 라벨 이전은 임시 라벨의 임시 이전이다. 평가 수치(35 → 59개)는 비교 대상 라벨이 달라져 이전 값과 단순 비교할 수 없다.
