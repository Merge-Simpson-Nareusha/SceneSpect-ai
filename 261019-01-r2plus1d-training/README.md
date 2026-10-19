# R(2+1)D-18 전용 학습·테스트 기록

이 폴더는 R(2+1)D-18 행동 인식 모델만 다룬다.

## 범위

- 입력: RGB temporal clip
- 초기 출력: `non_violent`, `violent`
- 후보 세부 행동: `fighting`, `hitting`
- backbone: torchvision `R(2+1)D-18` + Kinetics-400 pretrained weights
- 입력 전처리 초기값: 16 frames, resize `[128, 171]`, center crop `112×112`
- 제외: 객체 탐지 head, 무기 class, 객체 feature fusion, 무기별 행동 class

R(2+1)D-18은 객체 결과를 입력받지 않는다. RGB clip 안의 특정 사물 픽셀까지 완전히 제거할지는 별도 전처리·데이터 계약이 필요한 사용자 결정 사항이다.

## 문서

- [모델 구조와 확정 항목](MODEL-STRUCTURE.md)
- [학습 계획과 실행 기록](TRAINING-RECORD.md)
- [전용 테스트 기록](TEST-RECORD.md)

## 코드

- [`r2plus1d_training/model.py`](../r2plus1d_training/model.py): action-only model factory
- [`tests/test_r2plus1d_training.py`](../tests/test_r2plus1d_training.py): 구조·입력·라벨 범위 테스트

현재 기록은 학습 이전 설계와 smoke 테스트 단계다. GPU 학습 성능을 완료한 것으로 해석하지 않는다.
