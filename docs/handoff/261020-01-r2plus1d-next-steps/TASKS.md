1. [완료] RWF-2000 공식 train 1,600개를 seed 42로 stratified split하여 train 1,440개와 validation 160개의 manifest를 생성한다.
2. [부분] Jupyter 환경 감사: Python 3.8.10, PyTorch 1.9.0+cu111, torchvision 0.10.0+cu111, CUDA·RTX 3090×4 확인. `/shared`는 쓰기 가능 ext4 마운트, 여유 공간 152.3 GiB. MLflow 미설치·URI 미설정이라 tracking/artifact 저장 위치는 미확정. 데이터 manifest와 샘플은 원격 작업 폴더에 없고, 체크포인트만 존재. 최소 AVI 1개 업로드를 두 번 시도했으나 파일 선택창의 `열기`가 비활성이라 중단함. 마운트의 재시작 후 영속성은 확인되지 않음.
3. [완료] Kinetics native transform의 16-frame sampling, resize [128, 171], center crop 112×112, mean/std를 tensor smoke로 검증한다.
4. [부분] GPU smoke test로 NaN, step time, peak VRAM, batch size, checkpoint 저장을 확인하고 batch size를 정한다.
5. [대기] Classifier head-only warm-up을 3 epochs, learning rate 1e-3으로 실행하고 MLflow에 기록한다.
6. [완료: 기존 A100 실행] AdamW fine-tuning을 실행했다(당시 patience 5). 다음 학습 실행은 validation loss 2회 연속 비개선 시 조기 종료한다 (`--patience 2`).
7. [대기] Validation ROC-AUC와 recall/FPR을 검토해 held-out test에 사용하지 않을 recall 우선 threshold를 확정한다.
8. [대기] 확정 threshold로 held-out test 400개를 한 번 평가하고 결과와 디코딩·평가 누락 건수를 기록한다.
9. [대기] Third-party RWF checkpoint는 별도 비교 run으로만 실행하고 새 Kinetics baseline과 구분해 기록한다.
10. [대기] MLflow에 config, dataset manifest/digest, split, metric, ROC curve, checkpoint, 디코딩·평가 실패 건수를 기록한다.
11. [완료] 행동 모델 문서에서 객체 범위와 무기 관련 서술을 제거하도록 이전 요청의 적용 범위를 재검토한다.
12. [부분] 16×112 Kinetics native 입력 계약을 실제 video decode·transform pipeline에도 반영한다. `torchvision.io.read_video` import는 되지만 PyAV 미설치, 원격 샘플 업로드가 막혀 실제 decode·transform은 미검증.
