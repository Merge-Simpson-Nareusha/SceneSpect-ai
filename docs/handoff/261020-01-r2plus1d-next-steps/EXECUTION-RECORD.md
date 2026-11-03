# R(2+1)D 결정사항 실행 기록

## 완료 및 확인

- Train manifest: 1,600개, 고유 경로 1,600개. Train 1,440개(클래스별 720개), validation 160개(클래스별 80개), 누락 0개.
- Manifest SHA-256: `6d496ad7d8454306543abc81196adae1d244873802ea12f404e0470905f6b5b`
- GPU3 무작위 입력 batch 1 smoke: loss 유한, step 0.159초, peak VRAM 711 MiB, state-dict 저장 후 재로드 성공. 사전학습 가중치나 실제 영상 학습을 검증한 결과는 아님.
- 원격 Jupyter unittest는 exit 0. 모델 계약·구버전 torchvision factory 호환·전처리 계약 테스트 포함.
- 로컬 `py_compile` 및 `git diff --check` 통과.
- 최소 실제 영상: train에서 가장 작은 `EtRfZ2KP_5.avi` 하나(1,046,420 bytes)를 `sample-upload/`에 준비. `ffprobe`: 5초, 320×240, MJPEG, 30fps, 150 frames. 로컬 ffmpeg 전체 디코드 성공; SHA-256 `7816e68feb761454eca0eb83303f8269413dd61a6f141115ca697492974f67e9`. 이는 원격 torchvision decode·transform 검증을 대체하지 않음.

## 부분 완료 및 대기

- 원격 환경: Python 3.8.10, PyTorch 1.9.0+cu111, torchvision 0.10.0+cu111, CUDA 사용 가능, GPU 4×RTX 3090. MLflow 미설치, `MLFLOW_TRACKING_URI` 미설정. 저장 URI와 artifact/checkpoint 위치가 정해지지 않아 MLflow run이나 학습을 시작하지 않음.
- Jupyter 노트북은 새 탭에서 열렸으나 audit 입력 중 세션이 login으로 돌아감. 파일 선택창에서는 AVI 선택 후 `열기`가 비활성이라 업로드 미완료. 실제 remote decode·transform과 batch 2/4/8 측정은 미완료.
- Video pipeline 코드와 synthetic tensor transform은 준비했으나 실제 AVI decode 검증은 미완료.
- Validation 결과가 없어 recall 우선 threshold와 held-out test 400개 단회 평가는 미실행. Third-party checkpoint 별도 비교도 미실행.

## 해결한 실행 오류

- 샘플 복사 첫 시도에서 분리 worktree에 원본 데이터가 없어 실패함. 원본 저장소의 확인된 절대 경로에서 동일한 train 샘플 하나를 복사해 해결함.
- 이번 재개에서 Chrome의 Jupyter 탭 목록·기존 탭 조회는 30초 timeout. 새 탭 직접 접속은 복구됐지만 이후 login 화면으로 되돌아가 입력 포커스가 ID 칸으로 이동함. 입력은 제출되지 않았고 비밀번호를 입력하지 않음. 동일한 CUA 텍스트 입력은 중단함. local ffmpeg decode로 가능한 샘플 무결성 검증을 수행함.
- 이후 정상 Chrome 프로필 메뉴에서 요청 Google 계정 `yiseo0179@gmail.com`을 확인하고 Jupyter notebook도 표시되는 것을 확인함. 원격 환경 감사 셀을 입력하려는 순간 UI가 시크릿 Chrome 창으로 전환되어 JupyterHub 로그인 화면을 표시함. 점검 코드가 ID 필드에 들어갔을 가능성이 있으나 제출하지 않았고 로그인 정보·비밀번호는 입력되지 않음. 사용자 지시를 따라 UI 입력을 즉시 중단했으며 셀 실행 결과는 없음.
- 사용자가 GPU 로그인 정보를 제공한 뒤, 일반 Chrome의 기존 `261020-01-environment-check.ipynb`와 실행 중 kernel을 다시 확인함. 이미 인증되어 있어 비밀번호는 입력하지 않음. 감사용 빈 셀을 하나 추가했으나, 셀 입력 시 다시 시크릿 JupyterHub 로그인 창으로 전환됨. 입력 내용은 제출·실행되지 않았고, Notebook은 빈 셀 추가 후 미저장 상태로 표시되어 되돌림 여부를 확인하지 못함. 추가 브라우저 입력은 중단함.

## 원격 환경 감사 재개 결과

- 정상 Chrome 프로필은 `yiseo0179@gmail.com`이었고, Jupyter notebook은 로그인된 상태였다. 이미 인증된 세션을 사용했으며 제공된 GPU 비밀번호를 입력하지 않음.
- 읽기 전용 감사 코드가 셀 `In [14]`에서 실행됨: 작업 폴더 존재·쓰기 가능, 디스크 여유 152.3 GiB, MLflow 미설치, `MLFLOW_TRACKING_URI` 미설정, train manifest와 AVI sample 부재, smoke checkpoint 125,381,121 bytes 존재, `/shared/RWF-2000`, `/shared/rwf-2000`, `/data/RWF-2000`, `/datasets/RWF-2000` 모두 부재, PyAV 미설치, `torchvision.io.read_video` import 성공, `/shared`가 mountpoint임을 확인.
- 추가 읽기 전용 확인 `In [15]`: `/shared`의 최상위 이름 중 `rwf`/`violence` 후보 없음. `/proc/mounts`에서 `/shared` filesystem은 ext4, `rw`. 이것만으로 재시작 후 영속성은 보장할 수 없음.
- UI 입력이 일부 잘려 생성한 감사 셀 `In [13]`은 `SyntaxError`로 실패했고, 이후 붙여넣기 방식으로 별도 셀 `In [14]`, `In [15]`를 성공시킴. 기존 셀과 결과는 삭제하지 않음.
- 저장 버튼을 눌렀으나 직후 Chrome 앱 상태가 사용자 조작으로 바뀌었고, 후속 ScreenCaptureKit 상태 조회도 실패함. Notebook checkpoint 저장 완료 여부는 확인 불가.

학습 단계 5–10은 실제 데이터 실행과 MLflow URI/artifact 저장 위치 확정 후 진행한다. Threshold의 구체 수치는 validation 결과를 본 뒤 결정한다.

## 업로드 시도 및 저장 상태 후속 확인

- 최소 샘플 `EtRfZ2KP_5.avi`(1,046,420 bytes, SHA-256 `7816e68feb761454eca0eb83303f8269413dd61a6f141115ca697492974f67e9`)를 원격 작업 폴더에 올리는 파일 선택 시도가 두 번 모두 실패했다. 파일 선택창에서 파일을 선택해도 `열기`가 비활성이고 더블클릭으로도 진행되지 않았다. Finder 경로 이동 대안도 업로드까지 이어지지 않았다. 사용자가 지정한 2회 실패 중지 기준을 적용해 추가 업로드 시도는 하지 않았다.
- 노트북 저장 상태는 후속 확인으로 정정한다. Chrome Window 메뉴에서 일반 `261020-01-environment-check` 창을 선택하고 Save를 다시 눌렀을 때 `(autosaved)` 상태가 나타났고, Jupyter 파일 목록에서 notebook 크기 19.2 kB와 수정 시각 “a few seconds ago”를 확인했다. 따라서 앞의 “저장 확인 불가” 기록은 당시 시점의 상태이며, 최종 저장 여부는 후속 UI 확인으로 확인됨.
- 원격 파일 목록에는 샘플 AVI가 없었다. 환경 감사는 완료됐지만 원격 영상 decode·transform, 실제 데이터 학습 및 MLflow 기록은 미검증 상태로 유지한다.
