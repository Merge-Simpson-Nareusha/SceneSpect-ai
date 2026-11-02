# 비폭력 후보 추가 및 균형 표본 기록

작성일: 2026-10-20

## 목표와 기준

- 기존 폭력 후보 8개에 맞춰 학습 검토 대상 비폭력 후보를 8개로 구성한다.
- 기존 비폭력 표기 9개 중 사용자 검토로 `uncertain` 처리된 Short 3개는 균형 계산에서 제외한다.
- 따라서 기존 비폭력 후보 6개에 새 비폭력 후보 2개를 추가해 검수 전 후보 분포를 8:8로 맞춘다.
- 사람 승인 전에는 새 라벨을 `ai_provisional`로 유지한다. `uncertain` 3개도 원본 기록과 파일을 보존하되 학습 검토 대상에서 제외한다.

## 표본 방법

- YouTube 검색 질의: `Korean walking tour Seoul no talking street view`
- 검색 결과 20개를 표본 모집단으로 사용했다. YouTube 전체를 대표하는 무작위 표본은 아니다.
- 선택 난수 시드: `20261020`
- Python `random.Random(20261020).sample(..., 2)`로 검색 결과 목록에서 서로 다른 원본 2개를 선택했다.
- 각 원본 안에서 4초 구간 시작 시각은 두 번째 난수 생성기를 같은 시드로 초기화한 뒤, 원본 순서대로 `randrange(0, duration_seconds - 4)`로 뽑았다.

검색 결과 모집단 (순서대로):

1. `FuLb1lumUlo` — 행당역에서 신당역 힐링 산책 4K Seoul Street Walk (No Talking) - Local Korean Neighborhood Tour
2. `OVLfanvKsJU` — Seoul Night Streets 4K | Pure ASMR Walking Tour No Talking
3. `I_0PkXyievg` — Itaewon Seoul Walking Tour 4K | Daytime Street Life in Korea | No Talking
4. `LvFrowmsKYg` — Seongsu-dong — Brooklyn of Seoul, Walking Tour 4K
5. `mpTYO-8Dw5k` — Walk in the Rain Gangnam Street Seoul and Ambience Sounds | Travel Korea 4K HDR
6. `js_uUtSoc-s` — Seoul Myeongdong Walking Tour 4K 60fps | Sunny Day Street Food Alley (No Talking)
7. `ca9uN3QyDmQ` — [4K] Seoul Nightlife Adventure - BEST Street Markets, Party Districts & Urban River Walking Tour
8. `WPKKLmBbhu4` — Gangnam, Seoul Walking Tour 4K
9. `aUDgR3zgr6k` — Mangwon-dong Walking Tour, Seoul | Quiet Street Walk (No Talking, 4K)
10. `oOkbs1J_71I` — Places you can't miss in Seoul, Korea | Ambient tour (no talking)
11. `9JO_MciLlg4` — Hongdae Walking Street at Night, Seoul Walking Tour 4K
12. `oib4qGPy5r0` — Walk on Hongdae Street in Seoul on Friday Night | Korea Travel 4K HDR
13. `Uei_wn4qxoQ` — 4K Seoul Evening Walk - City Hall / Cheonggyecheon / Jongno / Myeongdong | Korea | 4K HDR | 4K Walk
14. `SRpMapyw6Aw` — Seoul Night Drive | Downtown Vibes | Chill Lofi Hiphop Beats | POV 4K HDR
15. `94S3w376w90` — Seoul Night Walk from Namsan to Myeongdong Street | 4K HDR
16. `unY9hqu9bEk` — SEOUL, South Korea Hongdae, the best district? | 4K Walking Tour
17. `9_1in01ZpKk` — Hongdae Night Walk | Seoul Street Vibes 4K (No Talking)
18. `OItp32kDWzE` — Street food tour in Seoul Korea (no talking walking tour)
19. `QC_kpvMqaRo` — Seoul City in 4K – Cinematic Street Views & Korean Vibes
20. `N73Y2ZZp0rk` — Silent Seoul Walk – Quiet Neighborhood Streets at 3AM | No Talking

## 선택·검토 결과

| Source | 구간 | split | 원본 메타데이터 | 시각 검토 |
|---|---:|---|---|---|
| `94S3w376w90` | 1883–1887초 | train | Seoul Walker, 2024-04-23, 2405.574초, 854×480, 60 fps | 골목을 걷는 장면이며 사람 간 신체 접촉·공격 행동 없음 |
| `9JO_MciLlg4` | 763–767초 | test | No Talking Walking 4K, 2025-10-30, 904.699초, 854×480, 30 fps | 보행자들이 거리를 걷는 장면이며 공격 행동 없음 |

두 원본은 480p 이하로 내려받았다. 후보 구간 클립은 4초로 추출했고 원본·clip SHA-256은 `sources/sources.json`, `metadata/clip_metadata.jsonl`, 검증 Manifest에 기록한다. 원본 SHA-256은 기존 네 원본과 비교해 중복되지 않았다.

## 권한과 검수 상태

사용자는 이번에 사용한 YouTube 영상의 저작권 허가를 받았다고 확인했다. 해당 확인은 `sources/sources.json`에 기록했다. 원본 영상과 후보 라벨은 사람이 승인한 최종 학습 데이터가 아니다. 기존 FiftyOne 검수 데이터베이스를 보존한 채 두 샘플을 추가했으며, 사용자가 `ground_truth`를 확인하고 승인해야 한다.

## 검증 결과

- `validate_dataset.py`가 19개 clip 파일의 존재, ffprobe 메타데이터, 전체 디코딩, SHA-256 중복, source-group split을 검사했다.
- 미디어·중복·split 오류는 없었다. 전체 label 필드 집계는 비폭력 11 / 폭력 8이며, 그중 `uncertain` 3개를 제외한 후보는 8:8이다.
- 검증 상태는 `blocked_or_failed`다. 19개 모두 사람 승인 전이므로 최종 학습 Manifest로 통과하지 않은 것이 의도된 결과다.
- FiftyOne의 기존 17개 검수 상태를 보존하고 새 후보 2개를 추가했다. 현재 `ground_truth`는 `uncertain` 3개, `unreviewed` 16개다.

## 제한

- 검색 질의가 서울 거리 산책 영상으로 한정되어 있어 표본은 일반적인 YouTube 비폭력 영상의 다양성을 대표하지 않는다.
- 각 후보는 4초 구간을 시각 검토했으며, 원본 영상 전체를 폭력 여부로 판정한 것은 아니다.
- 추가 후보 두 개를 제외한 기존 후보 14개도 `unreviewed` 상태다. 1:1은 검수 전 후보 수 기준이며 사람 승인 후 다시 계산해야 한다.
