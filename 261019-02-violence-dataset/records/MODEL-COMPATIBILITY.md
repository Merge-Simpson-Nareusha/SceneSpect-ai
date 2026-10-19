# R(2+1)D-18 호환성 기록

## 확인한 기존 기록

- `r2plus1d_training/model.py`: torchvision R(2+1)D-18 기반 2-class action-only 모델
- `tests/test_r2plus1d_training.py`: 현재 결정된 입력 shape `(1, 3, 32, 224, 224)`를 검사
- `261019-01-r2plus1d-training/README.md`: resize `[128,171]` 후 center crop `112x112`, 16 frames 기록
- `261013-rwf-2000-results/261013-01-rwf2000-r2plus1d-inference-result.md`: evaluator 실행 `16 frames / 112x112 / stride 2`
- checkpoint 기록에는 `32 frames / 224x224`가 별도로 남아 있지만, checkpoint 자체에는 입력 shape 메타데이터가 없다.

## 현재 결정

이번 데이터셋의 입력 계약은 **32 frames / 224×224**로 확정한다. 모델 입력은 `(N, C, T, H, W) = (N, 3, 32, 224, 224)`를 사용한다.

기존 `16×112` evaluator 기록은 과거 실행 기록으로 보존하지만 현재 데이터셋의 기준으로 사용하지 않는다. 정규화 mean/std와 temporal sampling stride는 별도 transform 구현을 확인한 뒤 추가 확정한다.

## 결론

이번 데이터셋은 원본 구간을 MP4 clip으로 보존하고, 입력 프레임 수·해상도 계약은 32×224로 기록한다. 다만 사람 라벨 승인과 실제 transform smoke test가 남아 있어 “checkpoint-native 전처리가 모두 검증된 완성 학습셋”은 아니다.

모델 사용 전 32×224 입력으로 checkpoint smoke test를 실행하고, 학습 당시 transform의 정규화·sampling 설정을 확인한다. 이번 작업에서는 학습을 실행하지 않았다.
