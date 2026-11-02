# 환경 및 도구 세팅 기록

작성일: 2026-10-19

## 확인된 환경

| 항목 | 버전/상태 |
|---|---|
| Python | `.venv` Python 3.12.0 |
| PyTorch | 2.14.0 |
| torchvision | 0.29.0 |
| OpenCV | 5.0.0 |
| NumPy | 2.5.3 |
| Ultralytics | 8.4.157 |
| pytest | 9.1.1 |
| FFmpeg/ffprobe | 9.0.2 |
| yt-dlp | 2026.08.19 |

## 이번에 설치한 것

- `.venv`에 `pytest` 설치: 저장소 테스트 실행용
- 공식 Ultralytics `yolo11n-pose.pt` 설치: COCO pose 보조 검토용
- Pose checkpoint SHA-256: `869e83fcdffdc7371fa4e34cd8e51c838cc729571d1635e5141e3075e9319dc0`

## 실행 원칙

- 모든 Python 실행은 저장소 `.venv/bin/python` 또는 `.venv/bin/pytest`를 사용한다.
- Pose 모델은 라벨 생성에 사용하지 않는다.
- 원본 다운로드에는 사용자가 확인한 라이선스 권한이 전제된다.
- 학습·fine-tuning은 수행하지 않는다.
