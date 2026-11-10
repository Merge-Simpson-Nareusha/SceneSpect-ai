# RUN-GUIDE: YAMNet 적용/미적용 GPU 평가 (서버 에이전트용 지시서)

이 문서만 따른다. 번들 압축을 푼 폴더가 작업 폴더다. 번들 무결성: 조각과 함께 올린 `yamnet-eval-261106.sha256`을 `sha256sum -c`로 대조한다(해시는 압축 파일 안에 넣을 수 없어 따로 둔다).

## 1. 무엇을 하는가
- 같은 영상 점수에 YAMNet을 적용한 버전과 적용하지 않은 버전을 비교한다. 후보 이벤트는 영상 점수만으로 정해지므로 두 버전이 같아야 한다(`candidates_unchanged=true`). 달라지는 것은 검토 큐 행 수, 영상이 놓친 폭력 숏의 표시 수, 음향 근거 비율(`separation`)이다.
- 영상: `data/korean-eval/videos/K*.mp4` 59개(한국어 CC BY, 약 30초). 숏 483개. 기준 숏(`shots.json`)은 서버 GPU 환경에서 만든 것이며 만든 환경은 `shots.meta.json`에 있다(2026-11-10 변경, 이전 로컬 기준은 `shots.local.json`).

## 2. 반드시 알 것 (결과 해석을 제한하는 사실)
- 라벨은 **AI 임시 라벨**이다. 사람이 확정한 숏은 0개다(`labels.json`의 `source`가 `ai` 또는 `ai-remap`, 24개 클립은 새 숏으로 옮긴 `ai-remap`).
- 양성 115숏은 영화·드라마 **연출 격투**(격투 스포츠·총격 포함)다. 실제 싸움과 예능·방송 양성은 없다. 영화 효과음과 음악이 섞여 있다.
- 체크포인트는 random split 기준이라 성능 보증이 없다. `audio_threshold` 0.3은 검증하지 않은 임시값이다.
- 따라서 결과에 "성능이 좋다/나쁘다/YAMNet이 유용하다" 같은 결론을 쓰지 않는다. 숫자와 조건만 보고한다. 다음 단계를 정하는 것은 사용자다.

## 3. 규칙
- 코드·라벨·설정 파일을 수정하지 않는다. 오류가 나면 고치지 않고 보고한다.
- 기존 서버 폴더(`shared/multimodal-fusion*`)를 덮어쓰거나 지우지 않는다. 체크포인트는 읽기만 한다.
- 설치는 사용자 승인 후 `INSTALL_OK=1`로만 한다. 공유 환경에는 설치하지 않고 `.venv-eval`(시스템 패키지 공유 가상환경)에만 한다.
- GPU는 VRAM 약 12 GB 이하로 쓴다(공유 GPU). R(2+1)D-18은 약 1 GB다. 코드가 TF를 CPU로 고정한다. 실행 중 `nvidia-smi`로 확인한다.
- 라벨 사이트(`tools/label_server.py`)를 서버에서 실행하지 않는다.
- 아래 "중단 조건" 중 하나에 걸리면 멈추고 보고한다. 우회하지 않는다.

## 4. 순서
1. **점검**: `nvidia-smi`, `python3 -c "import torch;print(torch.cuda.is_available())"`, `ffmpeg -version`, 체크포인트 경로 확인(`ls ../multimodal-fusion/models/r2plus1d18/best_randomsplit.pt`). 결과를 사용자에게 보고하고 설치 승인을 받는다.
2. **외부 접속 확인**: `curl -sI -m 10 https://huggingface.co | head -1`, `curl -sI -m 10 https://tfhub.dev | head -1`. 실패하면 모델 캐시가 필요하므로 중단. 서버에 기존 HF 캐시 폴더가 있으면 `export HF_HOME=<그 폴더>`로 쓴다.
3. **설치와 숏 일치 확인**: `INSTALL_OK=1 CKPT=<체크포인트 경로> bash tools/server_eval_setup.sh`. 마지막 줄이 `숏 일치: True`여야 한다.
4. **전체 실행**(백그라운드, 1~2시간 추정):
   `nohup .venv-eval/bin/python tools/run_eval_batch.py --data data/korean-eval --ckpt <체크포인트 경로> --out outputs/eval > outputs/eval.log 2>&1 &`
   `tail -f outputs/eval.log`로 진행을 본다. 첫 실패에서 멈춘다. 같은 명령을 다시 실행하면 끝난 클립은 건너뛴다. `--keep-going`은 사용자가 허락할 때만 쓴다.
5. **평가**:
   `.venv-eval/bin/python -m fusion.ablation outputs/eval/yamnet data/korean-eval/labels --shots data/korean-eval/shots.json > outputs/eval/ablation.json`
   `.venv-eval/bin/python -m fusion.ablation outputs/eval/yamnet data/korean-eval/labels --shots data/korean-eval/shots.json --sweep 0.05,0.1,0.2,0.3,0.5 > outputs/eval/sweep.json`
6. **시간**: `outputs/eval/timing.json`에서 `yamnet/`과 `no-yamnet/`의 평균 초를 계산해 보고한다.
7. **무결성**: `outputs/eval/no-yamnet/*.json`의 `events`가 `yamnet/*.json`의 후보 숏과 같은지 확인한다(숏 ID·`event_type` 비교).

## 5. 중단 조건 (멈추고 보고)
- 체크포인트가 없다 / CUDA를 쓸 수 없다 / ffmpeg가 없다.
- 외부 접속이 막혀 모델(CLIP, YAMNet)을 받을 수 없다.
- `숏 일치: False`. 전체 실행 전에 멈춘다.
- 실행이 첫 실패에서 멈췄다(오류 마지막 20줄을 보고).
- `fusion.ablation` 출력의 `skipped_clips`가 5개 이상이다(숏이 라벨과 달라진 클립이 많다는 뜻).
- `candidates_unchanged`가 `false`다(설계상 일어나면 안 된다).
- VRAM이 12 GB를 넘는다.

## 6. 보고 형식
1. 환경: GPU 이름, 파이썬/torch/tensorflow 버전, 체크포인트 경로, `sha256sum -c` 결과.
2. 실행: 성공·실패 클립 수, `skipped_clips`, 총 소요 시간, 버전별 평균 초.
3. 표: `audio_threshold`별 `review_rows`, `unverified_violent`, `unverified_nonviolent`, `supported_rate_violent`, `supported_rate_nonviolent`, `separation`, `candidate_precision`, `candidate_recall`(`visual_only`와 `with_yamnet` 나란히). 값이 `null`이면 `null`로 쓴다.
4. 위 §2의 한계 문장을 그대로 붙인다.
5. 결론 문장 없음. 파일 위치(`outputs/eval/ablation.json`, `sweep.json`, `timing.json`)만 적는다.
