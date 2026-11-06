#!/bin/bash
# GPU 서버 터미널에서 실행: 업로드 조각 합치기 → 풀기 → 설치 → 환경 확인 → 숏 일치 확인.
# 사용: cd shared/multimodal-fusion-261106 && bash tools/server_eval_setup.sh   (조각은 같은 폴더에 둔다)
set -e
cat yamnet-eval-261106.zip.part* > yamnet-eval-261106.zip
sha256sum yamnet-eval-261106.zip   # 로컬 yamnet-eval-261106.sha256과 같아야 한다
unzip -oq yamnet-eval-261106.zip
pip install -r requirements-gpu.txt
python - <<'PY'
import torch, tensorflow_hub  # noqa: F401
print("cuda:", torch.cuda.is_available())
PY
ffmpeg -version | head -1
# 숏 일치 확인용: 클립 1개를 돌려 shots가 data/korean-eval/shots.json과 같은지 본다.
CKPT=${CKPT:-../multimodal-fusion/models/r2plus1d18/best_randomsplit.pt}
CUDA_VISIBLE_DEVICES=0 python -m fusion.run data/korean-eval/videos/K002.mp4 --ckpt "$CKPT" --out outputs/check/K002.json --skip-speech --work outputs/check/work
python - <<'PY'
import json
a = json.load(open("outputs/check/K002.json"))["shots"]
b = json.load(open("data/korean-eval/shots.json"))["K002"]
print("숏 일치:", a == b)
PY
