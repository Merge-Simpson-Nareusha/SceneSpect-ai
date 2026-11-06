#!/bin/bash
# GPU 서버 터미널에서 실행(압축 푼 폴더에서): 조각 합치기 → 풀기 → 격리 환경 준비 → 확인 → 숏 일치 확인.
# 설치는 INSTALL_OK=1일 때만 한다(사용자 승인 후). 설치는 공유 환경이 아니라 .venv-eval에만 한다.
# 사용: INSTALL_OK=1 CKPT=/경로/best_randomsplit.pt bash tools/server_eval_setup.sh
set -e
if ls yamnet-eval-261106.zip.part* >/dev/null 2>&1 && [ ! -f yamnet-eval-261106.zip ]; then
  cat yamnet-eval-261106.zip.part* > yamnet-eval-261106.zip
  sha256sum -c yamnet-eval-261106.sha256   # 같이 올린 해시 파일과 일치해야 한다
  unzip -oq yamnet-eval-261106.zip
fi
: "${CKPT:?CKPT에 best_randomsplit.pt 경로를 지정한다}"
[ -f "$CKPT" ] || { echo "체크포인트 없음: $CKPT"; exit 2; }
if [ ! -x .venv-eval/bin/python ]; then
  [ "${INSTALL_OK:-0}" = "1" ] || { echo "설치 필요: .venv-eval 생성 + tensorflow>=2.16 tensorflow-hub==0.16.1 'setuptools<81' soundfile. 사용자 승인 후 INSTALL_OK=1로 다시 실행"; exit 3; }
  python3 -m venv --system-site-packages .venv-eval   # WHY: 공유 환경의 torch·numpy를 건드리지 않는다.
  .venv-eval/bin/pip install "tensorflow>=2.16" "tensorflow-hub==0.16.1" "setuptools<81" soundfile
fi
PY=.venv-eval/bin/python
$PY -c "import torch, tensorflow_hub; print('cuda:', torch.cuda.is_available())"
ffmpeg -version | head -1
nvidia-smi --query-gpu=name,memory.used,memory.total --format=csv
mkdir -p outputs/check
CUDA_VISIBLE_DEVICES=0 $PY -m fusion.run data/korean-eval/videos/K002.mp4 --ckpt "$CKPT" --out outputs/check/K002.json --skip-speech --work outputs/check/work
$PY - <<'PY'
import json
a = json.load(open("outputs/check/K002.json"))["shots"]
b = json.load(open("data/korean-eval/shots.json"))["K002"]
print("숏 일치:", len(a) == len(b) and all(x["shot_id"] == y["shot_id"] and abs(x["start_ms"] - y["start_ms"]) <= 100 and abs(x["end_ms"] - y["end_ms"]) <= 100 for x, y in zip(a, b)))
PY
