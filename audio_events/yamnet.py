"""YAMNet 자리. 미구현이므로 fusion은 evidence_status를 audio_not_run으로 기록한다."""

# ASSUMPTION: 미구현이라 False. 구현 전까지 fusion은 audio_not_run으로 기록한다.
AVAILABLE = False


def run(wav_path):
    """구현 시 [{"start_ms", "end_ms", "label", "score"}, ...] (0.96s 패치) 반환."""
    return []
