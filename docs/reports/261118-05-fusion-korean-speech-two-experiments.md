# Fusion 한국어 음성 실험 2개 (연출 격투 / 일상 수다)

실행일: 2026-11-18 · 실행: `tools/261118-02-run-fusion-api-video.py` (API → worker, CPU 4개 한도, CUDA 미사용, 조건별 1회)

## 입력
| 실험 | 영상 | 출처(YouTube, CC BY) | 길이 |
|---|---|---|---|
| 1 연출 격투 | `data/261118-02-two-experiments/fight.mp4` | 무비쀼 EP.089 (600–630초) | 30초 |
| 2 일상 수다 | `data/261118-02-two-experiments/daily.mp4` | 가령킴 Garyung in DE (200–230초) | 30초 |

DC 폭력갤러리 영상은 로그인·핫링크 제한과 실제 피해자·미성년자 포함 가능성 때문에 받지 않고, 사용자 승인 하에 연출 격투 영상으로 대체했다.

## 결과 (원본: `261118-04-experiment-{fight,daily}/summary.json`, `result.json`)
| 항목 | 연출 격투 | 일상 수다 |
|---|---:|---:|
| worker 처리 | 212.7초 | 191.8초 |
| 숏 / 영상 점수화 / 디코딩 실패 | 13 / 13 / 0 | 4 / 4 / 0 |
| Whisper 구간 | 2 | 11 |
| YAMNet 패치 / 최종 이벤트 | 43 / 1 | 56 / 0 |
| CPU 사용률 최대 (할당 400%) | 409% | 413% |

시각화: `261118-01-fusion-experiment-dashboard.html` 마지막 탭 (Worker 시점별 흐름·CPU 사용률 시간축 정렬).

## 한계
영상 1개씩이라 정확도·재현율은 산출하지 않는다. 신규 영상(Spoken Words) 결과는 대시보드에서 제외했고 원본 폴더 `261118-03-fusion-spoken-words`만 보존한다. CPU 값은 약 1–2초 간격 `docker stats` 표본이며 fusion.run 시작 전 지연은 추정(±1초)이다.
