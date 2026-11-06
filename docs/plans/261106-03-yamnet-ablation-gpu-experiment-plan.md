# 261106-03 YAMNet 적용/미적용 GPU 실험 계획 (미실행)

상태: **계획만 작성. 서버 접속·실행은 사용자가 브라우저를 열어 달라고 요청할 때 시작한다.** 관련: `261106-02-yamnet-ablation-plan.md`, `docs/plans/261103-01-gpu-upload-plan.md`.

## 1. 환경
- 서버: JupyterHub shared GPU(RTX 3090 24GB). 워크로드당 VRAM 약 12 GB 이하.
- YAMNet은 TF를 CPU로 고정한다(`audio_events/yamnet.py`). 서버에 `pip install tensorflow tensorflow-hub soundfile` 필요. 모델은 최초 실행 때 tfhub에서 받으며 서버 외부 접속이 막혀 있으면 `hf-cache`처럼 미리 올린다.
- 선행: `#12`(visual.py 손상) 정리 후 `python -m fusion.run`이 import 되는지 확인.

## 2. 조건 (같은 영상·체크포인트·threshold)
| 조건 | 명령 |
|---|---|
| A 영상 단독 | YAMNet 미설치 환경이 아니라, 같은 결과 JSON을 `fusion.ablation`이 `audio_ran=False`로 재계산 |
| B 전체 wav | `python -m fusion.run V --ckpt best.pt --out B.json --audio-unit whole` |
| C 숏 단위 | `python -m fusion.run V --ckpt best.pt --out C.json --audio-unit shot` |
- 영상 점수는 한 번만 구하면 되지만 현재 CLI가 매번 다시 계산한다. 점수 동일성은 JSON의 `windows`로 확인한다.
- 비교: `python -m fusion.ablation B.json labels.json`, `C.json`도 동일.

## 3. 데이터 (제안)
- 폭력 숏이 포함된 영상과 폭력 없는 영상(예능 포함)을 섞어 최소 영상 10개, 숏 100개 이상.
- 라벨: 숏 단위 `{"S0001": true, ...}` JSON. **숏 분할 결과가 실행마다 같아야 하므로** 라벨링은 `A` 실행 JSON의 숏 목록을 기준으로 한다.
- RWF-2000 클립은 학습 데이터와 겹칠 수 있고 숏 라벨이 없어 제외한다. 사람이 4프레임 이상 확인해 라벨링하고 라벨러를 기록한다.
- 영상에 실제 인물이 나오므로 git에 넣지 않는다(`data/` 로컬 전용).

## 4. 측정
`261106-02` §4 지표 전부, 조건별(B, C) 비교표. 추가로 `audio_short_shots` 수, 모델 호출 시간(조건당 wall-clock), `nvidia-smi` VRAM 최대.

## 5. 합격 기준 (제안, 미확정)
- 필수: B, C 모두 `candidates_unchanged=true`.
- YAMNet이 유용하다고 결론 내는 조건: `separation` ≥ 0.2이고 `unverified_nonviolent` 증가분이 `unverified_violent` 증가분보다 작음.
- 위 조건 미충족이면 "YAMNet은 부가 표시 이상의 정보가 없다"(04 §7(b) 후퇴안)로 결론.
- C가 B보다 `unverified_violent`가 낮으면 컷에 걸친 효과음 손실로 보고 짧은 숏 A안 또는 `whole` 유지를 재결정.

## 6. 위험
- 라벨 수가 적으면 `separation`이 불안정하다. 부트스트랩 신뢰구간은 이번 범위 밖.
- 패치 top-1만 저장하므로 충격음이 2순위면 놓친다.
- threshold 0.5는 미검증이다. 조건 비교는 같은 threshold로 하고, threshold 스윕은 별도 실험.
- TF가 GPU를 잡으면 12 GB 예산을 깬다. CPU 고정이 적용됐는지 `nvidia-smi`로 확인.

## 7. 순서
1. 사용자 브라우저 요청 → 접속 2. 코드 `audio_events/ fusion/` 업로드, TF 설치 3. 스모크 영상으로 B, C 실행해 JSON 키 확인 4. 라벨링 5. 전체 실행 6. `fusion.ablation` 표 7. 보고서를 `docs/reports/`에 `MMNN-` 이름으로 작성
