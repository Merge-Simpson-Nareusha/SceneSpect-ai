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

## 3. 데이터 (확정: 한국어 평가셋 60개)
- 위치: `data/korean-eval/` (영상은 로컬 전용 `.gitignore`, `manifest.json`·`shots.json`·`labels.json`·`labels/`는 커밋). 수집·라벨 과정은 `docs/reports/261106-02-korean-eval-dataset-report.md`.
- 구성: 한국어 제목·음성의 YouTube **CC BY** 영상에서 약 30초 구간 60개. 카테고리 `fight`(싸움·격투), `combat_sport`(격투 스포츠), `slapstick`(몸개그), `calm`(일상), `loud_negative`(함성·박수·비명 등 소리만 큰 비폭력). 소리가 큰 비폭력 영상을 넣은 이유는 YAMNet의 Shout·Yell·Screaming·Slap·Slam이 오탐을 내는지 보기 위해서다.
- 라벨: 숏 단위 `{"S0001": true}`. AI가 영상 프레임만 보고 만든 **임시 라벨**을 사용자가 뷰어(`tools/label_server.py`)에서 직접 확정·수정한다. 사람이 확정하지 않은 숏이 남아 있으면 실험을 시작하지 않는다(뷰어 상단 "사람 확정 n / 전체").
- 숏 ID는 `tools/make_shots.py`가 로컬에서 만든 것이다. 서버 `fusion.run`의 `shots`와 ID·구간이 같은지 §8 5단계에서 확인한다. 다르면 라벨을 시간 겹침으로 옮기는 별도 작업이 필요하다.
- 라이선스·출처는 `manifest.json`의 `license`, `source_url`에 있다. 영상은 git에 넣지 않고 서버에도 실험 목적으로만 올린다.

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

## 8. 서버 설치와 실행 지침 (YAMNet 있는 버전 / 없는 버전)
**진행 상태(2026-11-06)**: 사용자가 브라우저 접속을 허용했으나 `10.80.160.148:8888`이 응답하지 않았다(`curl` 8초 시간 초과, 이 Mac은 교내망 밖 `192.168.0.x`). 교내망에서 다시 시도해야 한다. 업로드 묶음은 준비됨: `gpu-bundle/yamnet-eval-261106.zip`(187 MB)을 9 MB 조각 20개(`gpu-bundle/parts/`)로 나눴다(브라우저 업로드 도구가 한 번에 10 MB 미만만 받는다). 서버 에이전트에게는 번들 루트의 `RUN-GUIDE.md`(원본 `261106-05-yamnet-eval-run-guide.md`)를 따르라고 지시한다. 조각 합치기·설치(승인 후 `.venv-eval`)·숏 일치 확인은 `tools/server_eval_setup.sh`, 무결성은 `yamnet-eval-261106.sha256`로 확인한다.

요구사항은 `requirements-gpu.txt`에 반영했다. 접속은 사용자가 브라우저를 열어 달라고 요청한 뒤에만 한다.

1. **업로드**: `audio_events/ fusion/ shot_split/ speech/ r2plus1d_training/ tools/ requirements-gpu.txt`, 체크포인트 `models/r2plus1d18/best_randomsplit.pt`, `data/korean-eval/`(영상·manifest·shots·labels). 허브에 같은 이름이 있으면 날짜 접미사로 분리한다.
2. **설치**: `pip install -r requirements-gpu.txt`. 새로 필요한 것은 `tensorflow>=2.16`, `tensorflow-hub==0.16.1`, `setuptools<81`(tensorflow-hub가 `pkg_resources`를 import)이다. `soundfile`은 기존 목록에 있다. ffmpeg·ffprobe가 서버에 있어야 한다.
3. **모델 파일**: YAMNet은 최초 실행 때 `https://tfhub.dev/google/yamnet/1`에서 약 17 MB를 받는다. 서버가 외부에 접속하지 못하면 로컬에서 받아 `TFHUB_CACHE_DIR`에 올린다.
4. **GPU 규칙**: R(2+1)D-18만 CUDA를 쓴다. TF는 코드가 CPU로 고정한다. 실행 중 `nvidia-smi`로 VRAM이 12 GB 이하인지 확인한다. 환경 확인: `python -c "import torch,tensorflow_hub;print(torch.cuda.is_available())"`.
5. **숏 일치 확인**: 클립 1개를 `python -m fusion.run clip.mp4 --ckpt ... --out t.json --skip-speech` 로 실행해 `t.json`의 `shots`가 `data/korean-eval/shots.json`의 같은 클립과 같은지 비교한다. 다르면 중단하고 보고한다.
6. **전체 실행**: `python tools/run_eval_batch.py --data data/korean-eval --ckpt models/r2plus1d18/best_randomsplit.pt --out outputs/eval`. 같은 코드·체크포인트로 `yamnet`(YAMNet 적용)과 `no-yamnet`(`--skip-audio`) 두 폴더를 만든다. 이미 있는 결과는 건너뛴다. 클립별 실행 시간은 `outputs/eval/timing.json`.
7. **평가**: `python -m fusion.ablation outputs/eval/yamnet data/korean-eval/labels --shots data/korean-eval/shots.json`(숏이 라벨과 다른 클립은 건너뛰고 `skipped_clips`에 기록). 출력의 `visual_only`(YAMNet 없는 버전)와 `with_yamnet`을 비교하고, `candidates_unchanged`가 `true`인지 먼저 본다. `no-yamnet` 폴더의 `events`와 `yamnet` 폴더의 후보 숏이 같은지도 확인한다.
8. **임계값**: 기본 `--audio-threshold 0.3`. 하한 스윕은 `fusion.ablation`이 JSON만 읽으므로 모델을 다시 돌릴 필요 없이 `--sweep 0.05,0.1,0.2,0.3,0.5`로 비교한다.
9. **보고**: 결과를 `docs/reports/`에 `MMNN-` 이름으로 저장하고 합격 기준(§5)과 대조한다.

## 9. 결과가 예상보다 낮을 때의 전환 계획 (사용자 결정: 실제 싸움 자료로)
1. 먼저 현재 평가셋(영화·드라마 연출 격투 양성)으로 §8을 끝까지 실행한다. 라벨은 AI 임시 라벨이며 보고서에 그렇게 표기한다.
2. 전환 기준(제안, 수치 미확정): 최적 `audio_threshold`에서도 `separation` < 0.1이거나 영상 `candidate_recall` < 0.5이면 "예상보다 훨씬 낮다"로 본다. 기준 밖이면 현재 세트로 결론을 낸다.
3. 전환 시 계획: 실제 싸움 영상(실제 격투가 찍힌 공개·허가 영상)으로 세트를 바꾼다. 새 수집은 사용자 승인이 필요하다(미성년자·피해자 식별·실제 사건 영상은 수집 금지 규칙 `EXCLUDE`와 충돌하므로 예외 범위를 먼저 정한다). 평가 방법(`fusion.ablation`, 지표, §8 지침)은 그대로 쓰고 `data/korean-eval`만 교체한다.
4. 낮은 원인 구분: 영화 효과음·음악이 소리 근거를 오염시킨 것인지(음향 쪽), 체크포인트 random split과 연출 영상 분포 차이인지(영상 쪽)를 `candidates_unchanged`와 `visual_only` 지표로 나눠 본다.

## 7. 순서
1. 사용자 브라우저 요청 → 접속 2. 코드 `audio_events/ fusion/` 업로드, TF 설치 3. 스모크 영상으로 B, C 실행해 JSON 키 확인 4. 라벨링 5. 전체 실행 6. `fusion.ablation` 표 7. 보고서를 `docs/reports/`에 `MMNN-` 이름으로 작성
