# Docker·원격 GPU 변경분 커밋 계획 및 실행 기록

- 작성일: 2026-11-12
- 실행 갱신일: 2026-11-17
- 목적: Fusion API 배포, 원격 GPU 준비, 장면 분할 메모리 개선을 의존성이 겹치지 않는 단위로 기록한다.
- 브랜치: `feature/261112-01-fusion-api-docker-deployment` (기준 HEAD `4c9cc70`)
- 상태: 아래 다섯 변경 커밋 완료. 이 실행 기록을 별도 문서 커밋으로 반영.

## 커밋 분리와 결과

| 커밋 | 내용 | 포함 범위 |
|---|---|---|
| `27de886` | Fusion API·Docker 배포 기능 | API, 작업 큐·worker, Docker/Compose/Nginx, 환경 예시, 배포 계획·handoff |
| `2256e2f` | Docker 및 모델 검증 기록 | E2E 계획·결과, 실제 영상 smoke 결과, 체크포인트 경로 조사 |
| `9a7f129` | 원격 CUDA 사용자 환경 스크립트 | CUDA 12.1 호환 실행 환경 준비 스크립트 |
| `d9ae264` | 원격 GPU 배포 진단·요청 | 서버 진단 보고서, Jupyter/GPU handoff 및 후속 요청 |
| `4b0d0ab` | 장면 분할 프레임 스트리밍 | CLIP 프레임 처리와 두 내부 호출부 |

## 검토 및 검증

- 각 커밋은 주제별로 따로 stage하고, staged 파일 목록을 확인했다.
- 커밋 전 `git diff --cached --check`를 실행했다.
- 프레임 스트리밍 변경에 `python -m py_compile shot_split/detector.py shot_split/api.py shot_split/main.py`를 실행했다.
- Docker/GPU 원격 배포는 이번 Git 정리 중 실행하지 않았다. 기존 검증 보고서에 적힌 결과 범위를 유지한다.
- Push와 merge는 수행하지 않았다.

## 버전 관리에서 제외한 로컬 자료

- `deploy/261117-01-fusion-gpu-server-bundle.tar.gz`: 체크포인트가 포함된 약 345 MiB 배포 묶음이다. 서버 전송용 산출물이므로 Git 커밋에는 넣지 않았다.
- `probe-code-261110.zip`: 기존 소스와 중복될 수 있는 과거 스냅샷이므로 추가하거나 삭제하지 않았다.
- `.env`와 체크포인트 원본: 비밀 설정과 대용량 모델 파일이므로 저장소에 포함하지 않았다.
