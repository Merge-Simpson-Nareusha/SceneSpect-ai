# YAMNet 적용/미적용 비교: 59개 클립 재평가 (서버 숏 기준)

RUN-GUIDE §6 형식. 결론 문장은 쓰지 않고 숫자와 조건, 파일 위치만 적는다.

## 1. 환경

- GPU: NVIDIA GeForce RTX 3090 (드라이버 535.247.01), 서버 `.venv-eval`, 파이썬 3.10
- 패키지(서버 `pip freeze`, 2026-11-10 확인): torch 2.14.1+cu126, torchvision 0.29.1+cu126, transformers 5.20.2, tokenizers 0.23.3, opencv-python-headless 5.0.0.93, numpy 2.2.6, pillow 12.3.0
- 이번 계산(`fusion.ablation`)은 모델을 다시 실행하지 않고 2026-11-09 서버 실행 결과(`outputs/eval/yamnet/*.json`, `outputs/eval/no-yamnet/*.json`)를 읽었다. 이 때문에 체크포인트 경로, `sha256sum -c`, tensorflow 버전은 이번에 다시 확인하지 않았다.
- 입력: 기준 숏 `data/korean-eval/shots.json`(서버 GPU `fusion.run` 결과로 교체, 환경 기록 `shots.meta.json`), 라벨 `data/korean-eval/labels.json`과 `labels/*.json`(24개 클립을 `ai-remap`으로 이전). 서버에는 `data-server-shots/`(새 폴더, 기존 폴더 미수정)에 압축 해제, 압축 파일 sha256 `9c3eb37c3882f1f8fad2705a3127e8bf49cc3e50721b7120fefd352881e0a34c`(로컬과 서버 일치).
- 계산 명령: `.venv-eval/bin/python -m fusion.ablation outputs/eval/yamnet data-server-shots/labels --shots data-server-shots/shots.json` (`--sweep 0.05,0.1,0.2,0.3,0.5`).

## 2. 실행

- 평가 클립 59개, `skipped_clips` 비어 있음, `candidates_unchanged` true, `threshold` 0.5.
- 무결성: `no-yamnet`의 이벤트(숏 ID·`event_type`)와 `yamnet`의 후보(`audio_only_unverified` 제외)가 59개 클립 모두 같음(차이 0개).
- 소요 시간(2026-11-09 `fusion.run` 실행, `timing.json`): 성공 59/59(두 버전 모두). `yamnet` 합계 1414.8초·평균 24.0초·최대 42.9초, `no-yamnet` 합계 1066.7초·평균 18.1초·최대 37.0초.

## 3. 표 (`audio_threshold`별, 평가 59개 클립)

`visual_only`는 모든 행에서 같다: `review_rows` 104, `unverified_violent` 0, `unverified_nonviolent` 0, `supported_rate_violent` null, `supported_rate_nonviolent` null, `separation` null, `candidate_precision` 0.5481, `candidate_recall` 0.4957. `with_yamnet`의 `candidate_precision`·`candidate_recall`도 모든 행에서 같다(0.5481, 0.4957).

| audio_threshold | review_rows | unverified_violent | unverified_nonviolent | supported_rate_violent | supported_rate_nonviolent | separation |
|---|---|---|---|---|---|---|
| 0.05 | 122 | 0 | 13 | 0.1404 | 0.0638 | 0.0765 |
| 0.1 | 114 | 0 | 9 | 0.1404 | 0.0213 | 0.1191 |
| 0.2 | 108 | 0 | 3 | 0.0526 | 0.0213 | 0.0314 |
| **0.3** | 108 | 0 | 3 | 0.0351 | 0.0213 | 0.0138 |
| 0.5 | 106 | 0 | 2 | 0.0 | 0.0 | 0.0 |

### 참고: 이전 기록과 값이 달라진 조건

- 이전 보고(2026-11-09): 평가 35개, `skipped_clips` 24개(서버 숏이 로컬 기준과 달라 제외), `audio_threshold` 0.3에서 `review_rows` 17(미적용)/20(적용), `candidate_precision` 0.3529, `candidate_recall` 0.8571.
- 이번 값은 평가 클립 수(35 → 59), 기준 숏(로컬 → 서버), 24개 클립의 라벨(`ai` → `ai-remap`)이 모두 바뀐 조건에서 계산했다. 두 값은 같은 조건의 비교가 아니다.
- 이전 35개 결과는 지우지 않고 `docs/reports/261109-01-yamnet-ablation-results-viewer/`의 뷰어 데이터에 남아 있다.

## 4. 한계 (RUN-GUIDE §2)

- 라벨은 **AI 임시 라벨**이다. 사람이 확정한 숏은 0개다(`labels.json`의 `source`가 `ai` 또는 `ai-remap`, 24개 클립은 새 숏으로 옮긴 `ai-remap`).
- 양성 115숏은 영화·드라마 **연출 격투**(격투 스포츠·총격 포함)다. 실제 싸움과 예능·방송 양성은 없다. 영화 효과음과 음악이 섞여 있다.
- 체크포인트는 random split 기준이라 성능 보증이 없다. `audio_threshold` 0.3은 검증하지 않은 임시값이다.
- 따라서 결과에 "성능이 좋다/나쁘다/YAMNet이 유용하다" 같은 결론을 쓰지 않는다. 숫자와 조건만 보고한다. 다음 단계를 정하는 것은 사용자다.

추가 조건(이번 갱신에서 생긴 것): 24개 클립 중 `[재대응·확인필요]` 표시가 붙은 숏이 2개(K011/S0023, K026/S0004)이고, 나머지 286개는 `[재대응]` 표시로 사람이 확인하지 않았다.

## 5. 파일 위치

- 서버 `~/shared/multimodal-fusion-261106/outputs/eval/ablation59.json`, `sweep59.json`, `timing.json`(2026-11-09 실행분), `ablation59.err`, `sweep59.err`
- 기존 `ablation.json`, `sweep.json`은 2026-11-09 35개 기준 결과로 수정하지 않았다.
