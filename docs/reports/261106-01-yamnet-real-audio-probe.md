# 261106-01 실제 YAMNet 탐침 결과 (스모크 영상 음성)

실행일: 2026-11-06 · 로컬(macOS, CPU) · 입력: `data/1103test-folder/requirements-gpu.mp4`의 오디오를 `ffmpeg -ac 1 -ar 16000`으로 추출한 wav (16.65초) · 숏: `261103-02` 스모크의 4개 숏
환경: 프로젝트 `.venv`와 분리한 임시 venv, `tensorflow 2.21.0`, `tensorflow-hub 0.16.1`, `soundfile 0.14.0`, tfhub `yamnet/1` 모델을 외부에서 내려받음.
이 문서는 실제 모델로 처음 돌린 관찰이며 폭력 판정 성능의 근거가 아니다(영상 1개, 정답 라벨 없음).

## 1. 코드·환경에서 확인된 문제
| 항목 | 관찰 | 조치 |
|---|---|---|
| `tensorflow_hub` import | `pkg_resources`가 없어 `ModuleNotFoundError` | `setuptools<81` 필요. 서버 설치 목록에 추가해야 함 |
| 클래스 이름 | `line.split(",")` 파싱이 `"Thump, thud"`를 `Thump`로 자름 (`Inside, small room`은 `Inside`로 중복) | `csv`로 파싱하도록 수정, 테스트 추가 |
| 짧은/꼬리 입력 | 300ms → 1프레임, 960ms → 1프레임, 1000ms → 2프레임, 1500ms → 3프레임. 모델이 꼬리를 패딩해 프레임을 더 낸다 | `patches_by_shot`이 길이 960ms 미만 패치를 버리는 현재 동작이 맞다. 계획서의 프레임 수식(`⌊(T−0.96)/0.48⌋+1`)은 실제와 다름 |

## 2. 전체 wav와 숏 단위 비교
| 방식 | 패치 수 | 컷에 걸친 패치 |
|---|---:|---:|
| 전체 wav | 34 | 7 |
| 숏 단위 | 30 | 0 |

## 3. 패치 라벨 (이 영상)
- top-1 라벨: 전체 wav 34개 중 `Speech` 32개. 나머지는 `Police car (siren)`, `Domestic animals`. 숏 단위도 비슷(`Speech` 28).
- 충격 계열(`Slap, smack`, `Thump, thud`, `Smash, crash`, `Bang`, `Whack, thwack`, `Slam`, `Crack`, `Thunk`, `Boom`)의 숏별 최대 확률은 모두 0.00 근처. `Crowd` 최대 0.14, `Screaming` 최대 0.05.
- AudioSet에는 `Punch` 클래스가 없다.

## 4. 해석
- 패치당 top-1만 저장하면 충격음은 거의 드러나지 않는다(Speech가 가린다). top-k 또는 클래스별 점수 저장이 필요하다(`261106-01-yamnet-decision-options.md`).
- 이 영상에서는 어떤 충격 클래스 필터를 써도 4개 숏 모두 `visual_only`가 된다. 이 영상의 몸싸움에는 YAMNet이 인식하는 충격음이 없다. 영상 후보를 소리로 뒷받침하는 용도로는 이 영상에서 정보가 없다.
- 숏 단위 + 숏 전체를 분석 구간으로 쓰면 숏 안의 패치는 항상 겹침이 0 초과이므로 겹침 허용 오차(D6)의 의미가 "숏 경계 겹침"에서 "숏 안 충격 패치의 최소 개수·지속"으로 바뀐다.

## 5. 클래스 5개 확정 후 재측정 (Shout, Yell, Screaming, Slap, Slam)
- 숏 단위 패치 30개, 건너뛴 숏 0개. 패치 label은 `Shout`, `Screaming`, `Slam`뿐이고 최대 score는 0.079.
- `AUDIO_THRESHOLD`별 결과: 0.3, 0.1은 4개 숏 모두 `visual_only`. 0.05는 S0004만 `audio_supported`(`Shout` 0.08).
- 이 영상의 몸싸움은 YAMNet 5개 클래스로는 거의 드러나지 않는다. 임계값을 낮춰 맞추면 거짓 근거가 늘 수 있으므로 하한은 라벨 있는 영상 여러 개로 정한다(261106-03).
