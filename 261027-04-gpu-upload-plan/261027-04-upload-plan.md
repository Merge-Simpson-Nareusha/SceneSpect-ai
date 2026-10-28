# GPU 서버(JupyterHub shared) 업로드 계획

작성일: 2026-10-27 · 상태: **계획만, 업로드 미실행** · 흐름: `../261027-03-multimodal-fusion-flow/261027-03-model-flow.mmd`
목표: GPU 서버에서 `영상 1개 → 숏 분할 → (R(2+1)D-18 ∥ 샷별 Whisper) → 융합 → 이벤트 JSON` 전체가 돌아가는 상태

## 1. 현황 (2026-10-27 확인)
- 외장 aside(Chrome 확장) 감지: 연결된 브라우저 1대(macOS, 로컬, 사용 중)
- 허브 접속 시 로그인 화면이 나옴 → aside 세션은 로그인 안 된 상태. 자격 증명은 입력하지 않음. 사용자가 해당 브라우저에서 직접 로그인 후 재개
- 허브 폴더(`shared`)의 기존 내용은 로그인 전이라 확인 못 함

## 2. 디렉토리 구조 (로컬 스테이징: `shared-tree/`)
shared/multimodal-fusion/ 아래 `code/ models/ hf-cache/ samples/videos/ outputs/ docs/` (표는 `shared-tree/README.md`). 업로드 전 허브의 `shared`에 같은 이름이 있는지 먼저 확인하고, 있으면 덮어쓰지 않고 날짜 접미사로 분리.

## 3. 업로드 대상과 순서
| 순서 | 대상 | 크기 | 비고 |
|---|---|---|---|
| 1 | `code/` 전체 | 작음 | 병합 완료 후. 평면 import를 패키지 import로 정리한 버전만 |
| 2 | `models/r2plus1d18/best.pt` | 359 MB | 현재 체크포인트는 random split 기준. **grouped 재학습 후 교체 예정**이므로 파일명에 `_randomsplit` 표기 |
| 3 | 환경 파일 `requirements-gpu.txt` | 작음 | torch/torchvision(서버 CUDA 맞춤), transformers, faster-whisper, onnxruntime, soundfile, opencv-python-headless |
| 4 | `hf-cache/` (CLIP ViT-B/32, faster-whisper) | 수 GB | 서버가 외부 접속 불가면 로컬에서 받아 업로드. 접속 가능이면 첫 실행 때 서버가 직접 다운로드 → 업로드 생략 |
| 5 | `samples/videos/` | 소수 | 스모크용 영상 2~3개 |
| 6 | YAMNet 모델 | 미정 | 구현 전. 구현 시 `models/yamnet/` |
- 제외: `yolo26*.pt`, `pose_rules/` (pose 보류), 학습 데이터셋(RWF-2000), `secret-docs/`, 토큰·키 파일
- 업로드 방식: 브라우저 업로드(대용량 `.pt`는 허브 업로드 한도 확인) 또는 허브 터미널의 `git clone`/`scp`. 큰 파일은 터미널 쪽 권장

## 4. 서버 설정 원칙
- VRAM: 워크로드당 약 12 GB 이하(GPU 공유). R(2+1)D-18 추론과 CLIP은 배치를 작게 시작(`BATCH_SIZE=16` → 필요 시 축소)
- 한 사이클 병렬 실행은 Whisper `cpu` / `int8`, R(2+1)D-18 `cuda`로 시작한다. `WHISPER_DEVICE="cuda"`, `compute_type="float16"`이면 fusion 실행기가 영상 추론을 끝낸 뒤 Whisper를 실행해 VRAM 동시 점유를 피한다. medium 유지 후 turbo 전환 여부 별도 결정
- 경로는 `shared-tree` 루트를 환경변수 `FUSION_ROOT`로 받아 하드코딩 제거, `HF_HOME=$FUSION_ROOT/hf-cache`
- ffmpeg/ffprobe가 서버에 있는지 확인(음성 추출·PTS에 필수)

## 5. 업로드 후 검증 (순서대로)
1. `python -c "import torch; print(torch.cuda.is_available())"` 와 ffmpeg 버전
2. R(2+1)D-18 체크포인트 로드 + 샘플 클립 1개 점수 출력
3. 숏 분할 샘플 1개 → 후보 JSON
4. Whisper 샘플 1개 → 샷별 전사·원본 타임스탬프 JSON
5. `fusion/run.py` 샘플 1개 → 영상과 샷별 Whisper 결과가 함께 있는 이벤트 JSON 생성 (YAMNet 미구현이면 `audio_not_run`)
6. 실행 중 `nvidia-smi`로 VRAM 12 GB 이하 확인

## 6. 열린 항목
- 사용자 로그인 후 허브 기존 폴더 구조 확인
- 서버의 외부 인터넷 가능 여부 (hf-cache 업로드 필요 여부 결정)
- 2026-10-28: main·fusion 코드 병합과 WAV 1회 추출 후 샷별 Whisper 전사 구현 완료. CPU Whisper와 GPU 영상 추론은 병렬, Whisper CUDA 설정은 순차 실행
- 남은 선행: 허브 로그인·공유 폴더 확인, 통합 코드 업로드, GPU 샘플 실행 및 VRAM 12 GB 확인
- 체크포인트 교체 시점 (grouped 재학습 후)
