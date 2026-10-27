# RWF-2000 R(2+1)D CPU 파일럿 결과

- 실행일: 2026-10-24
- Colab 노트북: `261024-01-rwf2000-r2plus1d-colab.ipynb`
- 장치: CPU (`torch.cuda.is_available() == False`, GPU 미할당)
- 데이터 아카이브: `RWF-2000.zip` (12,702,521,404 bytes), ZIP 무결성 확인 완료
- 압축 해제 AVI: 총 2,000개
  - `train/Train_Fight`: 800
  - `train/Train_NonFight`: 800
  - `val/Val_Fight`: 200
  - `val/Val_NonFight`: 200
- 학습/검증 manifest: 1,600개 (train 1,440; validation 160; 각 split 라벨 균형)
- AVI 디코드: 성공, 텐서 `(3, 16, 112, 112)`, `float32`
- 파일럿: train 4개(라벨별 2), validation 2개(라벨별 1), 사전학습 가중치 미사용
- 실행: warmup 1 epoch + fine-tune 1 epoch, batch size 2, worker 0

## 파일럿 지표

| 단계 | Train loss | Train accuracy | Validation loss | Validation accuracy | Recall | False positive rate | ROC AUC |
|---|---:|---:|---:|---:|---:|---:|---:|
| Warmup 1 | 1.1682 | 0.50 | 0.7664 | 0.00 | 0.00 | 1.00 | 0.00 |
| Fine-tune 1 | 0.8727 | 0.50 | 0.7284 | 0.50 | 1.00 | 1.00 | 0.00 |

검증 샘플이 2개뿐이고 무작위 초기화로 실행한 코드 확인용 파일럿입니다. 이 수치는 모델 성능으로 해석하면 안 됩니다.

## 저장 및 제한

- 전체 metric 기록은 `history.json`에 저장하고 이 보고서 폴더에 복사했습니다.
- 실행 코드와 데이터 manifest는 Colab 노트북 및 로컬 `r2plus1d_training/`에 있습니다.
- Colab 런타임에 체크포인트 다운로드가 시작됐지만 Mac에 `.pt` 파일이 생성된 것은 확인되지 않았습니다. Drive 마운트는 Google Drive for desktop의 9개 서비스 접근을 추가로 요청해 사용하지 않았습니다.
- T4가 할당되지 않아 전체 20 epoch 학습은 실행하지 않았습니다. Colab 런타임에 남은 체크포인트는 세션 만료 시 사라질 수 있습니다.
