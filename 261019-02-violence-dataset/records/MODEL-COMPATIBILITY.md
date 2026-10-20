# R(2+1)D-18 호환성 기록

## 확인한 기존 기록

- `r2plus1d_training/model.py`: torchvision R(2+1)D-18 기반 2-class action-only 모델
- `tests/test_r2plus1d_training.py`: 현재 결정된 입력 shape `(1, 3, 32, 224, 224)`를 검사
- `261019-01-r2plus1d-training/README.md`: 현재 계약인 Kinetics native `16 frames / 112×112`를 기록
- `261013-rwf-2000-results/261013-01-rwf2000-r2plus1d-inference-result.md`: third-party checkpoint를 쓴 과거 CPU 실행 기록
- third-party checkpoint 기록에는 `32 frames / 224×224`가 남아 있으나, 이번 baseline에는 사용하지 않는다.

## 현재 결정

첫 RWF-2000 baseline의 입력 계약은 **16 frames / 112×112**로 확정한다. 모델 입력은 `(N, C, T, H, W) = (N, 3, 16, 112, 112)`를 사용한다. resize `[128, 171]`, center crop `112×112`, Kinetics-400 공식 mean/std를 적용한다. (AI 가정; GPU smoke 검증 필요)

과거 third-party checkpoint 실행 기록은 별도 비교용으로 보존하지만, 첫 baseline의 성능 선택에 사용하지 않는다. 16 frame의 temporal sampling 구현과 공식 mean/std 적용은 transform smoke에서 확인한다.

## 결론

이번 후보 데이터셋은 원본 구간을 MP4 clip으로 보존한다. 첫 RWF-2000 baseline과 분리하며, 현재 후보의 사람 라벨 승인 전 상태는 유지한다.

모델 사용 전 RWF-2000에서 Kinetics native 입력으로 checkpoint smoke test를 실행하고, 공식 transform의 구현을 확인한다. 이번 후보 데이터셋에서는 학습을 실행하지 않았다.
