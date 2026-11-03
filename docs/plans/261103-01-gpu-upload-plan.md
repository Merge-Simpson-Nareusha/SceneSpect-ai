# GPU 서버(JupyterHub shared) 업로드 계획

작성일: 2026-11-03 · 상태: **업로드 완료(2026-11-03, 크기 검증만 완료), 서버 스모크 실행 전**
대체 대상: `261027-04-gpu-upload-plan`(2026-11-02 폐기, git `ec9dcd0^`에 남아 있음). 폴더 구조·순서는 그 계획에서 가져오고, 출력 형태는 최신 문서·코드 기준으로 갱신했다.
흐름·출력 기준: `261027-03-multimodal-fusion-flow/261027-03-model-flow.md` §5 (코드 `fusion/evidence.py`, `fusion/run.py`가 기준)

목표: GPU 서버에서 `영상 1개 → 숏 분할 → (R(2+1)D-18 ∥ 샷별 Whisper) → 융합 → 이벤트 JSON`이 돌아가는 상태.

## 1. 서버 폴더 구조 (`shared/multimodal-fusion/`)
| 경로 | 내용 |
|---|---|
| `code/` | `fusion/ shot_split/ speech/ audio_events/ r2plus1d_training/ requirements-gpu.txt` |
| `models/r2plus1d18/best_randomsplit.pt` | A100 학습 best 체크포인트 (random split 기준) |
| `samples/videos/` | 스모크용 영상 1개 |
| `hf-cache/` | CLIP ViT-B/32, faster-whisper medium. **서버가 외부 접속 불가일 때만** 업로드 |
| `outputs/` | 빈 폴더. 스모크 결과 JSON 저장 |
| `docs/` | `MANIFEST.md` (파일 목록·바이트 크기·SHA-256) |

허브의 `shared`에 같은 이름이 이미 있으면 덮어쓰지 않고 날짜 접미사(`-261103`)로 분리한다.

## 2. 업로드 대상 (결정)
- 체크포인트 원본: `runs/r2plus1d/261024-03-rwf2000-a100-training-report/best.pt` (376,061,593 bytes, `model`·`optimizer`·`scaler`·`history` 키 포함). `fusion/visual.py`가 `state["model"]`을 읽으므로 그대로 로드된다. 그룹 split 재학습 후 교체하며, 그래서 파일명에 `_randomsplit`을 붙인다.
- 스모크 영상 1개: `data/1103test-folder/requirements-gpu.mp4` (16.7초, 956x720, H.264 + AAC 오디오 있음 → 음성 경로도 검증된다).
- **제외**: `yolo26*.pt`, `pose_rules/`(보류), RWF-2000 데이터, `secret-docs/`, `runs/`의 CPU 파일럿·smoke 체크포인트, `data/rwf2000/checkpoints/*.pt`(출처 불확실), `speech/config.py-E`(백업 찌꺼기), 토큰·키.
- YAMNet은 미구현이라 올리지 않는다(`audio_not_run`).

## 3. 서버 설정 원칙
- VRAM은 워크로드당 약 12 GB 이하(RTX 3090 24GB 공유). 시작 배치는 `BATCH_SIZE=16`, 부족하면 축소.
- 시작은 Whisper `cpu`/`int8` + R(2+1)D-18 `cuda`(병렬). `WHISPER_DEVICE=cuda`, `WHISPER_COMPUTE_TYPE=float16`이면 영상 추론 후 Whisper를 순차 실행.
- `HF_HOME`은 `speech/config.py`가 `speech/work/hf-cache`로 기본 지정한다. 서버에서는 `shared/multimodal-fusion/hf-cache`로 덮어쓴다.
- ffmpeg/ffprobe가 서버에 있어야 한다(음성 추출·PTS).
- Whisper는 코드 기준 medium 유지(large-v3-turbo 전환은 별도 결정).

## 4. 업로드 후 검증 (순서대로)
1. `python -c "import torch; print(torch.cuda.is_available())"`, `ffmpeg -version`
2. R(2+1)D-18 체크포인트 로드 + 점수 출력
3. 숏 분할 → 숏 목록
4. Whisper 전사 → 샷별 구간 JSON
5. `python -m fusion.run samples/videos/requirements-gpu.mp4 --ckpt models/r2plus1d18/best_randomsplit.pt --out outputs/smoke.json`
6. 실행 중 `nvidia-smi`로 VRAM 12 GB 이하 확인

**스모크 통과 기준**: JSON 생성, 최상위 키가 model-flow §5.2와 일치, `events[*].evidence_status == "audio_not_run"`(이벤트가 있을 때), 이벤트마다 `transcript_span` 존재 가능, VRAM ≤ 12 GB. 이벤트가 0개여도 숏·점수가 있으면 파이프라인 통과로 본다(성능 판정이 아님).

## 5. 열린 항목
- 사용자 브라우저 로그인 후 허브 `shared`의 기존 폴더 확인 (접속은 사용자가 "브라우저 열어줘"라고 요청한 뒤에만)
- 서버 외부 인터넷 가능 여부 → `hf-cache/` 업로드 필요 여부
- 허브 업로드 크기 한도 (376 MB `.pt`는 터미널 `scp`/`git clone` 권장)
- 그룹 split 재학습 후 체크포인트 교체, threshold 0.5 확정

## 6. 업로드 실행 기록 (2026-11-03)
- 대상: `http://10.80.160.148:8888/user/teammergedgsw/` (클래식 Jupyter Notebook, 로그인된 aside 브라우저), 경로 `shared/multimodal-fusion/`. 기존 `models/r2plus1d18/`(빈 폴더, 10/27 생성)만 있어 덮어쓴 파일 없음.
- 방식: 로컬 `127.0.0.1` 읽기 전용 서버 → 페이지 JS → Contents API `PUT`. 파일 33개(.gitkeep 제외).
- 크기 오류: 없음. 체크포인트(376,061,593 B)를 base64 JSON 501,415,506 B 단일 `PUT`으로 보내 `201` 성공. 그래서 2GB 분할은 하지 않았다.
- 검증: 서버 쪽 파일 크기 33개가 MANIFEST와 일치. SHA-256은 서버 터미널에서 `shasum -a 256`으로 대조 필요(http 페이지에서는 브라우저 해시 불가).
- 남은 일: 서버 터미널에서 해시 대조, `pip install -r code/requirements-gpu.txt`, §4 스모크.
