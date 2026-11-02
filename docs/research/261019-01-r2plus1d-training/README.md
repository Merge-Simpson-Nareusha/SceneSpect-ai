# R(2+1)D-18 전용 학습·테스트 기록

이 폴더는 R(2+1)D-18 행동 인식 모델만 다룬다.

## 범위

- 입력: RGB temporal clip
- 초기 출력: `non_violent`, `violent`
- backbone: torchvision `R(2+1)D-18` + Kinetics-400 pretrained weights
- 입력 전처리: Kinetics-400 공식 transform의 16 frames, resize `[128, 171]`, center crop `112×112`, 공식 mean/std

## 문서

- [모델 결정과 실행 입력](MODEL-STRUCTURE.md)
- [학습 계획과 실행 기록](TRAINING-RECORD.md)
- [전용 테스트 기록](TEST-RECORD.md)

## 코드

- [`r2plus1d_training/model.py`](../../../r2plus1d_training/model.py): action-only model factory
- [`r2plus1d_training/video.py`](../../../r2plus1d_training/video.py): 16-frame Kinetics decode/transform pipeline
- [`tests/test_r2plus1d_training.py`](../../../tests/test_r2plus1d_training.py): 구조·입력·라벨 범위 테스트

현재 기록은 학습 이전 설계와 smoke 테스트 단계다. 실제 데이터 학습 성능을 완료한 것으로 해석하지 않는다.
