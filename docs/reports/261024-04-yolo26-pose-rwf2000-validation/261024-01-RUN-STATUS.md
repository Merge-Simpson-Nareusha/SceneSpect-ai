# RWF-2000 YOLO26 Pose 규칙기반 검증 상태

- 상태: 경로별 캐시를 적용한 로컬 CPU train/validation 평가 완료; Colab validation 산출물은 미확보
- 목표 split: 제공된 manifest 그대로 사용 (train 1,440 / validation 160; 총 1,600행)
- 모델: 로컬 `yolo26m-pose.pt`; Google Drive의 `RWF-2000-transfer` 폴더에 Colab용 가중치와 실행 코드를 올림
- Colab: A100 런타임을 설정하고 CUDA/A100 확인 셀 실행 완료
- 데이터: 재연결된 A100 세션에서 RWF-2000.zip(12,702,521,404 bytes), pose-code.zip(24,597 bytes), yolo26m-pose.pt(49,036,866 bytes) 확인

## 준비된 변경

- `pose_rules/rwf2000.py`: 문자열 label과 `path` 필드를 쓰는 RWF manifest에서 train으로 규칙값을 선택하고 validation을 평가하는 실행기
- `pose_rules/evaluate.py`: threshold, confusion matrix, FPR, Violent F1, Macro F1, PR AUC, ROC AUC 등 평가 지표 추가
- `pose_rules/cache.py`, `pose_rules/extract.py`: YOLO 모델을 재사용해 video별 모델 재초기화를 피하고, video 간 tracker 상태를 초기화
- `261024-01-yolo26-pose-rwf2000-colab.ipynb`: 데이터명 길이 문제의 manifest 경로 remap, 규칙 튜닝·평가, 작은 결과 archive 다운로드 셀

## 실행을 막은 문제

Chrome Colab에서 “결과 표시용 JavaScript 파일을 로드할 수 없음” 오류가 발생했습니다. 화면은 Google 로그인 액세스 만료 또는 third-party cookie 제한 가능성을 안내했습니다. 새로고침 후 Colab/A100 화면이 다시 열렸지만 데이터 다운로드 셀 진행 중 오류가 재발했습니다. 별도 Aside 세션에서 다운로드 진행을 확인했으나, 이후 창 제어가 실패했습니다.

이후 재접속에서 Colab 런타임 파일시스템이 초기화된 것을 셀 15의 `FileNotFoundError: /content/rwf-pose-transfer/pose-code.zip`로 확인했습니다. A100을 다시 연결해 셀 14를 실행했고 세 파일이 런타임에 존재함을 확인했습니다. 셀 15는 성공했고, 서버에서 네 폴더의 AVI 수가 800/800/200/200, manifest 행이 1,600개임을 확인했습니다.

Pose 평가 실행 시 manifest 경로의 일부 파일명이 Linux의 파일명 제한을 넘어 `OSError: [Errno 36] File name too long`가 발생했습니다. 로컬 manifest의 가장 긴 경로 성분은 UTF-8 508바이트이고, ZIP 안의 대응 이름은 1,156바이트를 넘습니다. macOS에서는 해당 파일을 열 수 있지만 Colab Linux에서는 `Path.is_file()` 단계에서 실패합니다. 초기 이름 remap은 ZIP 경로 문자열과 manifest의 깨진 인코딩 문자열이 달라 긴 이름을 모두 매핑하지 못했습니다.

Aside에서 평가 셀 실행 중 `sys` import 누락도 확인되어 별도 import가 있는 셀을 추가했습니다. 이어서 manifest의 파일명 접두부/숫자 접미부로 ZIP의 안전한 이름과 연결하는 보정 셀을 추가했지만, Aside UI 조작이 셀 실행을 확인 가능한 출력으로 반영하지 못했습니다. 동일한 Colab 제어 방식은 추가로 반복하지 않았습니다. Chrome에서 같은 노트북을 열었지만 별도 새 A100 런타임 연결 화면으로 나타나 기존 런타임 파일에 접근할 수 없었습니다.

초기에 기존 전체 노트북 실행이 잘못 시작되어 CPU 런타임에서 RWF ZIP 다운로드가 362MB까지 진행된 뒤 중단됐습니다. 학습 셀은 실행되지 않았습니다. 이후 A100으로 다시 연결해 별도 pose-run 다운로드를 시작했고, 그 셀에서 10.3/12.7GB까지 확인했습니다.

위 내용은 Colab 실행 당시의 기록입니다. 이후 동일 manifest(1,440 train / 160 validation)와 로컬 `yolo26m-pose.pt`를 사용해 Mac CPU에서 평가했습니다. 1,600개 모두 디코딩됐으며, 실제 지표와 재현 아티팩트는 `261024-02-LOCAL-RESULTS.md`와 `run-local-cpu/`에 기록했습니다. 로컬 결과는 Colab 결과와 동일한 실행 결과로 간주하지 않습니다.

첫 로컬 실행을 사후 점검하면서 cache key가 basename뿐이라 train fight/non-fight 폴더에 공통 basename이 있는 209개 경로가 충돌할 수 있음을 발견했습니다. 그 실행의 JSON을 `261024-04-INVALID-RESULT-cache-key-collision.json`으로 격리했습니다. 원본 AVI와 manifest를 수정하지 않았고, 캐시 키를 전체 영상 경로 해시로 변경했습니다. 이전 실행 순서상 각 basename의 첫 경로 캐시 1,391개를 옮기고 두 번째 경로 209개를 다시 추론했습니다. 최종 검증 결과는 이 경로별 캐시 실행에서 나온 JSON입니다. 현재 원본 RWF 폴더는 AVI 2,000개(800/800/200/200)이며 manifest SHA-256도 기록값과 일치합니다.

## 재개 지점

Colab에서 별도로 재실행할 경우 긴 파일명 매핑을 먼저 검증한 뒤 A100에서 평가하고 결과 JSON을 저장해야 합니다. 현재 로컬 실행 산출물은 Colab 런타임 산출물을 대체하지 않습니다.
