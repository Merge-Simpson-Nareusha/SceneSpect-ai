# 261103-02 퓨전 모델 결과물 요약 (API 전송용 데이터 포함)

기준일: 2026-11-03 · 입력: `data/1103test-folder/requirements-gpu.mp4` (16.65초) · 실행: GPU 서버 스모크 (`261103-01-gpu-smoke-test-result.md`)
파이프라인: 숏 분할(CLIP+HSV) → 영상 R(2+1)D-18 ∥ 샷별 Whisper medium+VAD → Late Fusion → 후보 이벤트

## 1. 폴더 구성
| 경로 | 내용 | 용도 |
|---|---|---|
| `api/payload.json` | **외부 API 전송용 본문.** 영상 메타, 모델 정보, 숏, 이벤트(라벨·timestamp·점수·전사), 설정 | API 요청 body |
| `api/events.csv` | 검출 라벨 이벤트 표 (ms와 `HH:MM:SS.mmm`) | 검토·집계 |
| `api/transcript.csv` | 전사 구간 표 | 검토·자막 |
| `raw/smoke.json` | `python -m fusion.run` 원본 출력(서버 `outputs/smoke.json`과 내용 동일, 서버 파일 크기 1,718자 일치로 확인) | 원본 보관 |
| `media/video_shots/S000x.mp4` | 숏 경계로 자른 영상 | 숏별 검토 (로컬 전용, git 제외) |
| `media/audio_shots/S000x.wav` | 숏 경계로 자른 음성(모노 16 kHz PCM16) | 숏별 검토 (로컬 전용, git 제외) |

## 2. 영상·음성 분할 결과 (숏)
| shot | 시작 | 끝 | 길이 | 영상 파일 | 음성 파일 |
|---|---|---|---:|---|---|
| S0001 | 00:00:00.000 | 00:00:00.972 | 0.97s | `S0001.mp4` | `S0001.wav` |
| S0002 | 00:00:00.972 | 00:00:05.428 | 4.46s | `S0002.mp4` | `S0002.wav` |
| S0003 | 00:00:05.428 | 00:00:06.970 | 1.54s | `S0003.mp4` | `S0003.wav` |
| S0004 | 00:00:06.970 | 00:00:16.653 | 9.68s | `S0004.mp4` | `S0004.wav` |

- 분석 단위는 숏 전체이며 분할 기준 시각은 원본 영상 타임라인(ms)이다. 음성은 전체 WAV를 한 번 만든 뒤 숏 구간으로 잘라 전사했다.
- 숏 분할 정확도는 정답 컷이 없어 미검증이다.

## 3. 검출 라벨과 순간 (이벤트)
| event_id | shot | label | 구간 | visual_score | evidence_status | review |
|---|---|---|---|---:|---|---|
| E0001 | S0001 | `physical_violence_candidate` | 00:00:00.000–00:00:00.972 | 0.6287 | `audio_not_run` | pending |
| E0002 | S0002 | `physical_violence_candidate` | 00:00:00.972–00:00:05.428 | 1.0000 | `audio_not_run` | pending |
| E0003 | S0003 | `physical_violence_candidate` | 00:00:05.428–00:00:06.970 | 0.8136 | `audio_not_run` | pending |
| E0004 | S0004 | `physical_violence_candidate` | 00:00:06.970–00:00:16.653 | 0.9706 | `audio_not_run` | pending |

- threshold 0.5(기본 고정값, 미검증) 이상인 숏만 이벤트가 된다. 이번 영상은 4개 숏 모두 해당한다.
- 점수는 숏 하나당 하나이며 숏 안의 "정확한 폭력 순간"은 구하지 않는다. 이벤트 구간은 숏 전체다. 더 세밀한 순간 timestamp는 현재 모델 구성으로 제공되지 않는다.

## 4. 전사 (Whisper medium + Silero VAD, 한국어)
| shot | 시작 | 끝 | 텍스트 |
|---|---|---|---|
| S0002 | 00:00:01.462 | 00:00:02.742 | 어 시럽 |
| S0002 | 00:00:03.042 | 00:00:04.222 | 어 시럽 |

- 다른 숏에서는 발화 구간이 검출되지 않았다. 전사 정확도는 검증하지 않았다.
- 위협 발화(R-VERBAL)는 수정 중이라 이벤트로 만들지 않고 전사 구간만 이벤트에 붙인다.

## 5. API 전송 시 주의
- `payload.json`의 `schema_version`은 `1.0`이다. 필드 정의는 `docs/plans/261027-03-multimodal-fusion-flow/261027-03-model-flow.md` §5의 이벤트 행 + 이 폴더의 확장 필드(`event_id`, `*_time`, `shots[].video_clip/audio_clip`)다.
- `audio_events`는 YAMNet 미구현이라 빈 배열이고 `evidence_status`는 `audio_not_run`이다. 수신 측이 `visual_only`와 구분해야 한다.
- 최종 판정은 사람이다(`review_status=pending`). 이 데이터는 후보이며 폭력 확정이 아니다.
- 영상·음성 클립은 실제 인물이 나오는 파일이라 git에 넣지 않고 로컬에만 보관한다. API로 보낼 때는 `payload.json`의 경로가 아니라 별도 업로드 경로를 정해야 한다.
- 체크포인트는 random split 기준이고 threshold 미검증이라 점수를 성능 근거로 쓰면 안 된다.
