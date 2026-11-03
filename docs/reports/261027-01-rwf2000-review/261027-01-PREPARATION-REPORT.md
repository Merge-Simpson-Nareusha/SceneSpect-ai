# RWF-2000 비교 평가 준비와 오류 영상 검토

작성일: 2026-10-27

## 1단계: 공통 평가 파일 확인

- 기존 manifest: `261020-01-r2plus1d-next-steps/train-validation-manifest.jsonl` (SHA-256은 `review-data.json` 기록)
- 총 1,600행(train 1,440 / validation 160), 경로 중복 없음.
- 원본 폴더의 AVI 2,000개 중 manifest 경로 1,600개가 전부 존재함.
- YOLO 결과 JSON의 validation 경로 160개가 manifest의 validation 160개와 정확히 일치함.
- R(2+1)D 체크포인트: `261024-03-rwf2000-a100-training-report/best.pt`, fine-tune epoch 4. 기존 Colab 보고서에서는 validation 3건이 경로 길이 때문에 누락됐으나, 로컬 재평가에서는 160/160을 처리했고 디코딩 실패는 0건이었다.
- threshold 0.5 재평가: TP 63 / FP 2 / TN 78 / FN 17. 검토 화면은 오답 19개(FN 17, FP 2)만 포함하며 정답 분류 141개는 제외함.
- 오류 영상 19개를 H.264 MP4 검토 사본으로 변환했고 각 파일을 `ffprobe`로 확인함. 원본 AVI는 수정하지 않음.

## 2단계: 원본 그룹 split 고정

원본 그룹은 파일명 끝의 `_숫자.avi`를 제거한 stem으로 정의했다. 그룹 키를 클래스 폴더 사이에서도 공통 적용해 같은 stem이 split을 건너는 것을 막았다.

- 기존 random split: 765개 추정 원본 그룹 중 91개가 train과 validation 양쪽에 있었고, 그 그룹에 속한 클립은 454개.
- 새 후보 split: `grouped-train-validation-manifest.jsonl`에 별도 저장. seed 42, `StratifiedGroupKFold(n_splits=10, shuffle=True)`의 첫 fold를 사용했다.
- 새 분포: train 1,441개 / validation 159개; validation 폭력 79개, 비폭력 80개; 그룹 중복 0.
- 기존 manifest와 학습 결과는 수정하지 않았다. 새 split은 그룹 단위 재학습·재평가를 위한 후보 고정본이다.

파일명 stem은 원본 영상 ID를 추정하는 기준이며 영상 내용 자체로 중복을 검증한 결과는 아니다.

## 3단계: 재설정한 오류 검토 조건

**현재 화면에서 할 수 있는 일:** 기존 체크포인트의 기존 validation 추론 결과를 진단 목적으로 확인한다. `review-data.json`에는 FN/FP만 넣었고 TP/TN은 제외했다. 브라우저 화면에는 R(2+1)D 점수와 YOLO 점수도 참고 정보로 표시한다. YOLO 점수는 YOLO 설정의 기존 threshold 1.0 기준 결과와 함께 확인한다.

**모델 비교·개선 근거로 사용하기 위한 조건:**

1. 새 grouped manifest를 기준으로 양 모델의 학습/규칙 선택을 다시 실행한다.
2. 두 모델이 정확히 같은 validation 파일 159개를 평가한다.
3. 모든 파일의 예측 점수를 파일 경로와 함께 저장한다. 디코딩 실패는 오탐/미탐으로 간주하지 않고 별도 목록에 남기며, 완전 비교가 필요하면 실패 원인을 해결한 뒤 재실행한다.
4. 검토 화면은 R(2+1)D의 고정 threshold 0.5에서 FN/FP만 보여주고, threshold 조정은 오류 영상 라벨링이 끝난 뒤 별도 실험으로 기록한다.
5. 사람의 장면 메모는 모델 예측·정답 라벨과 분리해 보존한다. 화면 검토만으로 데이터 정답을 자동 수정하지 않는다.

현재 준비한 영상 화면은 위 조건을 만족하기 전의 **역사적 checkpoint 오류 확인용**이다. 이 결과로 group split 기준 성능을 주장하거나 threshold/hard negative를 확정하지 않는다.

## 실행 방법

`README.md`에 적힌 명령으로 로컬 웹 플레이어를 연다. 서비스는 `127.0.0.1`에만 바인딩하며 검토용 변환 영상만 제공한다. Colab에서 새 group split 실험을 할 때는 manifest와 체크포인트를 Colab에 배치하고 같은 평가/검토 절차를 실행해야 한다.
