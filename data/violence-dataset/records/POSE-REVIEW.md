# COCO Pose 보조 검토

Pose는 사람·관절 위치를 얻기 위한 보조 특징 후보이며, 폭력 정답 라벨 생성기에 사용하지 않는다.

## 현재 확인

- 프로젝트의 Python 환경에 `ultralytics`와 `cv2`가 설치되어 있어 로컬 pose checkpoint를 주면 probe 실행이 가능하다.
- `scripts/pose_probe.py`는 checkpoint를 자동 다운로드하지 않는다.
- 공식 `yolo11n-pose.pt` checkpoint를 설치하고 세 원본에 대해 30프레임마다 probe를 실행했다.

## 실제 probe 결과

| source | sampled frames | frames with people | detected people/keypoint instances |
|---|---:|---:|---:|
| `NZxGYkV_-p0` | 659 | 620 | 929 |
| `0mJV2BFUrvc` | 23 | 18 | 35 |
| `riZyfarT8v0` | 430 | 395 | 1,229 |

세 결과는 사람과 관절을 추출할 수 있다는 가능성을 보여주지만, 검출 confidence·ID 유지·가림률을 기록하지 않은 smoke probe다. 상세 JSON은 `records/pose_probe-*.json`에 있다.

## 적용 가능성

- 두 사람이 가까이 붙는 격투 구간에서는 사람 박스가 겹치고 관절이 서로 가려질 가능성이 높다.
- 빠른 동작과 모션 블러에서는 관절 위치가 불안정할 수 있다.
- 전신이 화면 밖으로 나가거나 세로 영상의 작은 피사체가 되면 관절 누락이 생길 수 있다.
- 따라서 pose는 RGB R(2+1)D 입력을 대체하지 않고, 향후 별도 보조 특징 또는 분석용 시각화로만 검토한다.
