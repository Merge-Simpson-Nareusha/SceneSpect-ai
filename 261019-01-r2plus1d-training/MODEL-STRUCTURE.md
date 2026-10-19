# R(2+1)D-18 모델 구조 확정안

## 1. 목적

R(2+1)D-18은 영상의 시간적 행동 패턴만 분류하는 전용 모델로 둔다. 객체 탐지나 무기 인식은 이 모델의 구조·입력 계약·학습 라벨·출력에 포함하지 않는다.

## 2. 학습 이전에 AI가 확정할 수 있는 항목

| 항목 | AI 가정 | 상태 |
|---|---|---|
| backbone | torchvision `r2plus1d_18` | AI 가정·조건부 확정 |
| pretrained | `R2Plus1D_18_Weights.KINETICS400_V1` | AI 가정·조건부 확정 |
| 입력 모달리티 | RGB only | AI 가정·조건부 확정 |
| 입력 shape | 모델 입력은 `(B, C, T, H, W)`, 초기 `T=16`, crop `112×112` | AI 가정·GPU 검증 필요 |
| 초기 head | 단일 linear classifier head | AI 가정·조건부 확정 |
| 초기 출력 | `non_violent`, `violent` 2-class | AI 가정·사용자 확인 필요 |
| 객체 입력 | 없음 | 확정 원칙 |
| 무기 전용 head/class | 없음 | 확정 원칙 |
| 객체 feature fusion | 없음 | 확정 원칙 |
| 세부 행동 확장 | `fighting`, `hitting` 후보 | 사용자 라벨 계약 필요 |

## 3. 의도적으로 확정하지 않은 항목

아래 항목은 서로 다른 의존성이 두 개 이상 연결되어 있으므로 AI가 임의로 채우지 않는다.

| 결정 항목 | 연결된 의존성 | 사용자에게 필요한 결정 |
|---|---|---|
| 출력 라벨 | annotation taxonomy + loss/head + 평가 지표 | binary `violent/non_violent`로 시작할지, `fighting/hitting` multi-label로 갈지 |
| 무기 픽셀 노출 정책 | 원본 영상 + 사람/영역 annotation + crop/mask 전처리 | RGB 전체 clip을 허용할지, 사람 crop/mask 또는 샘플 제외를 적용할지 |
| 시간 출력 | clip label + start/end annotation + sliding-window 정책 | clip-level score만 낼지, temporal interval까지 낼지 |
| threshold 목표 | false-negative 비용 + validation/calibration set | recall 우선인지 precision 우선인지, 목표 수치가 무엇인지 |
| 학습 batch/input 해상도 | GPU VRAM + 처리량 + 해상도 품질 | `16×112×112`를 고정할지 `224×224`를 비교할지 |
| 데이터 조합 | 라이선스 + 라벨 호환성 + source-group split | RWF-2000만 사용할지, XD-Violence/자체 데이터를 추가할지 |

## 4. 사용자 온보딩 입력 양식

다음 값만 채우면 학습 전 모델 구조를 고정할 수 있다.

```text
[필수]
1. 출력 방식: binary / multi-label
2. binary가 아니면 세부 action label 목록:
3. RGB clip 내 무기 픽셀 처리: 허용 / crop·mask / 샘플 제외
4. 시간 출력: clip score / start-end interval
5. 최우선 오류: false negative / false positive

[환경]
6. GPU 종류와 VRAM:
7. 목표 batch size 또는 처리량:
8. 사용할 데이터셋과 각 데이터셋의 라벨·라이선스 확인 여부:
```

## 5. 구조 경계

R(2+1)D-18의 결과는 `action_type`, `score`, `evidence`, `abstained` 후보 필드로 기록한다. 객체 결과나 무기 결과를 이 모델의 score에 합산하지 않는다. 전체 서비스에서 별도 객체 경로를 유지할지는 이 전용 모델의 결정 범위 밖이다.
