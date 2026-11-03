# R(2+1)D-18 결정사항·다음 작업

작성일: 2026-10-19

## 확정된 범위

- 첫 학습은 RWF-2000으로만 진행한다.
- 첫 모델은 torchvision `R2Plus1D_18_Weights.KINETICS400_V1`에서 시작한다.
- 모델 출력은 `violent` / `non_violent` 이진 분류다.
- `violent`는 타격·발차기·공격적 몸싸움이다.
- `non_violent`는 공격이 없는 장면이다.
- `uncertain`은 화질·가림 등으로 판단할 수 없는 장면이다.
- `excluded`는 잘못 잘렸거나 학습에 부적합한 장면이다.
- 첫 RWF-2000 학습에는 `uncertain`·`excluded`를 적용하지 않는다.
- 객체 입력·객체 head·객체 feature fusion은 행동 모델에 연결하지 않는다.

## 데이터·분할

- RWF-2000 공식 train 1,600개를 사용한다.
- train 1,600개에서 stratified split으로 train 1,440개와 validation 160개를 만든다.
- split seed는 `42`다.
- 공식 held-out test 400개는 원본 라벨과 분할을 유지한다.
- test에서 디코딩·평가 실패가 발생하면 대체·재분할하지 않고 누락 건수를 결과에 기록한다.
- 기존 17개 자체 후보 clip은 첫 RWF-2000 baseline 학습에 사용하지 않는다.

## 입력·전처리

- 입력 tensor는 `(N, 3, 16, 112, 112)`다.
- Kinetics native 전처리를 사용한다.
- resize는 `[128, 171]`이다.
- crop은 center crop `112×112`다.
- 정규화는 Kinetics-400 공식 mean/std를 사용한다.
- train augmentation은 첫 baseline에서 적용하지 않는다.
- temporal sampling 구현은 Kinetics transform smoke에서 확인한 뒤 고정한다.
- `32 frames × 224×224`는 이번 학습에 사용하지 않는다.
- third-party RWF checkpoint의 `32×224` 설정은 별도 성능 비교 이력으로만 보존한다.

## 학습 설정

- loss는 이진 분류용 `CrossEntropyLoss`를 사용한다.
- optimizer는 AdamW를 사용한다.
- warm-up은 classifier head-only, 3 epochs, learning rate `1e-3`으로 한다. (AI 가정)
- full fine-tuning은 전체 backbone, head learning rate `1e-4`, backbone learning rate `1e-5`로 한다. (AI 가정)
- weight decay는 `1e-4`다. (AI 가정)
- full fine-tuning은 최대 20 epochs다. (AI 가정)
- early stopping은 validation loss 기준, patience 5다. (AI 가정)
- batch size는 GPU smoke test의 VRAM·처리량 측정 뒤 결정한다.

## 평가·threshold

- validation에서 ROC curve와 ROC-AUC를 산출한다.
- ROC-AUC는 모델 선택에 사용한다.
- threshold는 validation 결과에서 recall 우선으로 별도 결정한다.
- threshold 설정에는 held-out test를 사용하지 않는다.
- 확정 threshold로 held-out test 400개를 한 번 평가한다.
- test 결과로 가중치·threshold·split을 다시 선택하지 않는다.

## MLflow·실행 환경

- config, dataset manifest/digest, split, metric, ROC curve, checkpoint, 디코딩·평가 실패 건수를 MLflow에 기록한다.
- MLflow onboarding과 metric-querying 보조 skill 2개를 설치했다.
- MLflow tracking URI와 artifact 저장 위치는 실제 원격 환경에서 확인한 뒤 지정한다.
- 목표 Jupyter 환경은 `http://10.80.160.148:8888`이다.
- 현재 자동화 환경에서는 브라우저 표면·native pipe를 사용할 수 없어 kernel을 열지 못했다.
- 터미널에서 해당 주소 연결도 실패했다.
- GPU·VRAM, CUDA, PyTorch, torchvision, MLflow 버전은 kernel에서 첫 번째로 기록한다.

## 현재 검증·이력

- RWF-2000 archive와 checkpoint는 `261013-rwf-2000-data/`에 있다.
- 과거 third-party checkpoint CPU 결과는 accuracy `0.7175`, macro-F1 `0.6957`, violent recall `0.4500`이다.
- 과거 결과는 third-party checkpoint의 native 조건과 다른 입력으로 실행됐으므로 새 Kinetics baseline과 비교하지 않는다.
- `tests/test_r2plus1d_training.py`의 16-frame·112×112 forward 계약 테스트 3개는 통과했다.
- 전체 unittest 중 FiftyOne 검토 워크플로 테스트 1개는 sandbox의 macOS process 조회 권한 부족으로 실패했다.
- 이전 전용 모델 작업은 `feature/261019-01-r2plus1d-training` branch의 commit `c1a79ef`에 기록됐다.

## 남은 사용자 결정

- MLflow tracking URI
- MLflow artifact/checkpoint 저장 위치
- validation ROC 확인 뒤 최소 recall 또는 허용 FPR 수치

## 다음 작업 순서

1. RWF-2000 train 1,600개의 stratified `1,440 / 160` manifest를 seed `42`로 생성한다.
2. Jupyter kernel에서 GPU·VRAM·라이브러리·MLflow 연결을 기록한다.
3. Kinetics native transform의 16-frame sampling, resize, crop, mean/std를 tensor smoke로 검증한다.
4. GPU smoke로 NaN, step time, peak VRAM, 가능한 batch size, checkpoint 저장을 확인한다.
5. head-only warm-up 3 epochs를 실행하고 MLflow에 기록한다.
6. 전체 fine-tuning을 최대 20 epochs 및 patience 5로 실행한다.
7. validation ROC-AUC와 recall/FPR을 검토해 threshold를 확정한다.
8. 확정 threshold로 held-out test 400개를 한 번 평가하고 결과·누락 건수를 기록한다.
9. third-party RWF checkpoint는 별도 비교 run으로만 실행한다.

## 문서 정합성 후속 작업

- 현재 모델 구조 관련 문서에서 객체 범위와 무기 관련 서술을 행동 모델 문서에서 완전히 제거하는 이전 요청을 재검토한다.
- 16×112 Kinetics native 계약을 구현 코드의 실제 video decode·transform pipeline에도 반영한다.
