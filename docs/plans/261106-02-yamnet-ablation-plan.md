# 261106-02 YAMNet 적용/미적용 성능 차이 트러블슈팅 계획

작성일: 2026-11-06 · 브랜치: `fix/261106-02-yamnet-ablation-troubleshooting` (기준: `feature/261106-01-yamnet-audio-path`) · 상태: 코드·테스트 완료, **실험은 미실행**

## 1. 트러블슈팅 과제
- 증상: GPU 스모크(`261103-01`)에서 4개 숏이 모두 `physical_violence_candidate`가 되었고, YAMNet 없이도 결과가 좋아 보였다. 근거는 정답 라벨 없는 영상 1개뿐이다.
- 질문: YAMNet을 적용하면 미적용 대비 **무엇이 달라지는가**를 숫자로 보인다. 달라지지 않으면 그 사실을 증명한다.
- 비교 대상: (A) 영상 단독 (B) 영상+YAMNet 전체 wav 격자 (C) 영상+YAMNet 숏 단위.

## 2. 구조상 차이 (가설의 출발점)
| 항목 | A 영상 단독 | B 전체 wav | C 숏 단위 |
|---|---|---|---|
| 후보 생성 | 영상만 | 영상만 | 영상만 |
| `evidence_status` | 전부 `audio_not_run` | `visual_only`/`audio_supported`/`audio_only_unverified` | 같음 |
| 패치 격자 | — | 0ms부터 480ms 간격, 컷에 걸침 | 숏 시작부터, 컷에 걸치지 않음 |
| 0.96 s 미만 숏 | — | 컷 클리핑으로 부분 겹침 | 건너뜀(`audio_short_shots`) |
| 모델 호출 | — | 1회 | 숏 수만큼 |

- 가설 H1: 후보 집합은 A·B·C가 같다(원칙상 음향은 후보를 만들지 않는다). 코드와 테스트로 보장.
- 가설 H2: YAMNet이 바꾸는 것은 (a) 검토 큐 행 수, (b) 영상이 놓친 폭력 숏을 `unverified_impact`로 표시하는 수, (c) `audio_supported` 비율이 폭력/비폭력 숏에서 다른 정도(separation)뿐이다.
- 가설 H3: 숏 단위(C)는 컷에 걸친 효과음을 놓쳐 B보다 recall 성격의 지표가 낮을 수 있다.

## 3. TDD 단계
1. (Red) `tests/test_yamnet_ablation.py` 작성: 불변식, 지표 계산, 라벨 누락 오류, 숏 단위 패치 경계, `--audio-unit`. 구현 전 `ImportError`로 실패 확인.
2. (Green) `fusion/ablation.py`, `audio_events/yamnet.py`(`patches_by_shot`, `run_shots`), `fusion/run.py`(`--audio-unit`, `audio_patches` 저장) 구현.
3. (Refactor) 기존 `test_audio_fusion.py` 가짜 의존성을 새 경로에 맞춤.
4. (Experiment) GPU 실험은 `261106-03` 계획서. 지금은 하지 않는다.

## 4. 산출 지표 (`python -m fusion.ablation RESULT.json LABELS.json`)
`candidate_precision`, `candidate_recall`, `review_rows`, `unverified_violent`, `unverified_nonviolent`, `supported_rate_violent`, `supported_rate_nonviolent`, `separation`, `candidates_unchanged`. 분모 0이면 0이 아니라 `null`.

## 5. 완료 기준
- 코드: 위 테스트 전부 통과(완료).
- 실험: `261106-03`의 합격 기준을 충족하거나, 충족 못 한 이유를 보고서로 남긴다.

## 6. 한계
- 이 단계의 숫자는 가짜 YAMNet(고정 점수)으로 만든 로직 검증이다. 실제 모델 성능이 아니다.
- 패치당 top-1만 쓰므로 2순위 충격 클래스를 놓칠 수 있다(`261106-01` 결정안).
