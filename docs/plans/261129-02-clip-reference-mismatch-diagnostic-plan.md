# CLIP 장면 분할 reference 불일치 재현 계획

- 작성일: 2026-11-29
- 질문: 2026-11-18 Fusion 결과는 12 cuts(13 shots)를 기록했지만 2026-11-27 B2.0 FP32 세 반복은 모두 14 cuts(15 shots)였다. 플랫폼·디코딩 차이인지, 장면분할 구현 변경인지 구분한다.
- 입력: `docs/reports/261118-04-experiment-fight/fight.mp4` (30초, 900 frames; 실행 때 SHA-256 계산)
- 모델: `openai/clip-vit-base-patch32`; 로컬 Hugging Face snapshot revision과 weight SHA-256을 실행 때 기록한다.

## 근거와 가설

기존 reference JSON은 13 shots이며 `1cf4367` 커밋에 포함됐다. 같은 커밋에서 `shot_split/detector.py`가 전체 프레임을 저장한 뒤 임베딩하던 구현에서 스트리밍·batch 임베딩 구현으로 변경됐다. B2.0 세 결과는 14 cuts로 반복 안정성이 확인됐다. 이로부터 **구현 경로가 reference와 다른 것이 유력한 설명**이지만, 아직 이전 구현과 모델을 같은 실행 환경에서 맞대지 않았으므로 확정하지 않는다.

## 비교 절차

1. `1cf4367^`의 `shot_split/` 코드와 현재 `HEAD` 코드를 같은 네이티브 ARM64 `.venv`(Python 3.12, Torch 2.14.0, OpenCV 4.14.0, Transformers 현재 설치 버전)에서 순차 실행한다.
2. 양쪽 모두 offline HF 캐시, CPU 2 threads, 같은 입력 SHA·모델 revision·weight SHA·threshold 설정을 쓴다. 측정 lock을 유지하고 실행 전 load <6을 기다린다.
3. 각 버전의 cuts·timestamp, 처리시간, 환경 지문을 저장하고 2026-11-18 reference timestamps와 비교한다.
4. 이전 코드가 reference 12 cuts를 재현하고 현재 코드가 14 cuts를 재현하면 구현 경로 변경으로 분류한다. 둘 다 reference와 다르면 원인을 미확정으로 남기고 추정값으로 채우지 않는다.

## 실행 결과

- 기존 B2.0 runtime W4 (Torch 2.7.1 / OpenCV 4.10.0 / Transformers 4.57.1)에서 old `1cf4367^`와 현재 코드를 같은 네이티브 ARM64 프로세스 조건으로 각각 재생했다.
- 두 버전은 같은 input SHA-256, CLIP weight SHA-256, 14개 cut timestamp와 cut/refinement score를 냈다. 즉 streaming/batch 구현 변경은 기준 결과의 12 대 현재 14 차이 원인이 아니다.
- reference 실행에는 해당 runtime, Git SHA, model SHA 기록이 없으므로 원인은 역사 자료만으로 확정할 수 없다. 현재의 14-cut 출력을 재현 가능한 기준으로 기록한다.

이 진단은 CLIP FP32 기준 출력 비교이며 양자화 후보의 속도·정확도 판정으로 사용하지 않는다.
