# R(2+1)D-18 전용 테스트 기록

## 테스트 범위

전용 테스트 모델은 다음 세 가지를 확인한다.

1. 기본 모델이 action-only binary classifier인지
2. `(B, C, T, H, W)` 입력을 처리하고 2-class logits를 반환하는지
3. 무기 관련 label이 전용 모델 API에서 거부되는지

## 현재 실행 결과

실행 명령:

```bash
.venv/bin/python tests/test_r2plus1d_training.py -v
```

현재 결과:

- 3 tests passed
- `non_violent` / `violent` 기본 head 확인
- `(1, 3, 16, 112, 112) → (1, 2)` forward 확인
- `weapon`, `firearm`, `knife`, `shooting`, `stabbing` label 거부 확인

이는 모델 구조·계약 테스트이며, 데이터셋 성능이나 GPU 학습 성능을 의미하지 않는다.

## 다음 테스트 입력

- 공식 pretrained weight를 사용한 단일 clip forward
- RWF-2000 train/validation manifest 누수 검사
- smoke 학습의 loss·NaN·checkpoint 저장
- calibration/test 분리 확인
- GPU peak VRAM·throughput 측정

## 2026-10-20 진행 검증

원격 Jupyter Python 3.8.10 / PyTorch 1.9.0+cu111에서 `python -m unittest discover -s tests -v`를 실행했고 exit 0이었다. 모델 입력 계약, 구버전 torchvision factory, 16-frame sampling 및 Kinetics transform, 잘못된 frame shape 거부를 확인했다. 이전 3-test 기록은 당시 실행 결과로 유지한다. 실제 AVI decode는 아직 확인하지 않았다.
