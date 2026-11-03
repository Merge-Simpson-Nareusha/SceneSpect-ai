"""모델·VAD·경로 설정 파일"""

import os
from pathlib import Path

# =========================
# Whisper 설정 (A/B 공통)
# =========================

WHISPER_MODEL_SIZE = "medium"
WHISPER_DEVICE = os.environ.get("WHISPER_DEVICE", "cpu")
WHISPER_COMPUTE_TYPE = os.environ.get("WHISPER_COMPUTE_TYPE", "int8")
CPU_THREADS = 6

# =========================
# 경로
# =========================

ROOT = Path(__file__).resolve().parent
VIDEO_DIR = ROOT / "videos"  # 전사할 영상을 넣는 폴더
OUTPUT_DIR = ROOT / "outputs"  # 영상별 결과 폴더
WORK = ROOT / "work"  # 변환한 음성과 모델 캐시

os.environ.setdefault("HF_HOME", str(WORK / "hf-cache"))

# 전사 대상 확장자 (음성 파일도 같은 방식으로 처리함)
MEDIA_EXTENSIONS = {
    ".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v", ".flv", ".wmv",
    ".mpg", ".mpeg", ".ts", ".mts", ".3gp",
    ".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg",
}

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

# 낮은 음량의 발화를 보수적으로 남기고 문장 앞뒤에 여유를 둠
# 1,500ms는 침묵 판정 대기 시간이며 고정 길이 분할이 아님
VAD_OPTIONS = dict(
    threshold=0.45,
    min_speech_duration_ms=0,
    min_silence_duration_ms=1500,
    speech_pad_ms=500,
)

NAMES = {
    "A": "Whisper medium",
    "B": "Whisper medium + Silero VAD",
}
