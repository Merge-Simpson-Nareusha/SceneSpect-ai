"""URL과 모델 설정. 다른 영상은 VIDEO_URL만 바꾸고 실행합니다."""

import hashlib
import os
from pathlib import Path

from utils import get_start_seconds

# =========================
# 분석할 유튜브 URL
# =========================

VIDEO_URL = "https://www.youtube.com/watch?v=MgdXR4vTtxQ"

# =========================
# Whisper A/C 공통 설정
# =========================

WHISPER_MODEL_SIZE = "medium"
WHISPER_DEVICE = "cpu"
WHISPER_COMPUTE_TYPE = "int8"
CPU_THREADS = 6

# =========================
# Qwen과 ForcedAligner 설정
# =========================

# 16GB Mac의 메모리 사용량을 줄이는 CPU bfloat16 설정입니다. MPS는 별도 검증 후 변경하세요.
QWEN_MODEL_NAME = "Qwen/Qwen3-ASR-1.7B"
ALIGNER_MODEL_NAME = "Qwen/Qwen3-ForcedAligner-0.6B"
QWEN_DEVICE = "cpu"
QWEN_DTYPE = "bfloat16"
QWEN_ATTENTION = "sdpa"
QWEN_BATCH_SIZE = 1
QWEN_MAX_NEW_TOKENS = 4096

# 문맥을 유지하는 긴 청크입니다. 2초 단위로 자르는 설정이 아닙니다.
QWEN_CHUNK_SECONDS = 60.0

# None이면 설치된 Node 실행 파일을 자동으로 확인합니다.
NODE_PATH = None

# =========================
# 저장 경로
# =========================

ROOT = Path(__file__).resolve().parent
WORK = ROOT / "work"

os.environ.setdefault("HF_HOME", str(WORK / "hf-cache"))
os.environ.setdefault("NUMBA_CACHE_DIR", str(WORK / "numba-cache"))
os.environ.setdefault("PYTORCH_ENABLE_MPS_FALLBACK", "1")

# =========================
# 디코딩과 Silero VAD 옵션
# =========================

WHISPER_OPTIONS = dict(
    language="ko",
    task="transcribe",
    beam_size=5,
    temperature=0.0,
    condition_on_previous_text=True,
    word_timestamps=True,
    initial_prompt=None,
    hallucination_silence_threshold=2.0,
)

# 낮은 음량의 발화를 보수적으로 남기고, 문장 앞뒤에 여유를 둡니다.
# 1,500ms는 침묵 판정 대기 시간이며, 고정 길이 전사 분할이 아닙니다.
VAD_OPTIONS = dict(
    threshold=0.45,
    min_speech_duration_ms=0,
    min_silence_duration_ms=1500,
    speech_pad_ms=500,
)
NAMES = {
    "A": "Whisper medium",
    "B": "Qwen3-ASR 1.7B",
    "C": "Whisper medium + Silero VAD",
}
START = get_start_seconds(VIDEO_URL)
KEY = hashlib.sha256(VIDEO_URL.encode()).hexdigest()[:10]
RUN = WORK / KEY
OUT = ROOT / "outputs" / KEY
