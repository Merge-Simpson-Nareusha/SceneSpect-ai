"""VAD 적용 전사 원문을 TXT와 영상 기준 SRT로 저장합니다."""

from config import OUT, START
from utils import format_timestamp, save_json


def export_transcript(result):
    """텍스트를 교정하거나 요약하지 않고 모델 원문을 그대로 저장합니다."""
    (OUT / "transcript.txt").write_text(result["text"], encoding="utf-8")
    cues = []
    for index, segment in enumerate(result["segments"], 1):
        start = format_timestamp(START + segment["start"]).replace(".", ",")
        end = format_timestamp(START + segment["end"]).replace(".", ",")
        cues.append(f"{index}\n{start} --> {end}\n{segment['text']}\n")
    (OUT / "transcript.srt").write_text("\n".join(cues), encoding="utf-8")
    save_json(
        OUT / "transcript_info.json",
        {
            "source": "C",
            "model": result["model"],
            "vad_filter": True,
            "vad_options": result.get("vad_options", {}),
            "decoding_options": result.get("options", {}),
            "segment_count": len(result["segments"]),
            "transcribe_seconds": result["transcribe_seconds"],
            "note": "VAD 적용을 기본 출력으로 선택했으며, 정답 정확도가 가장 높다는 뜻은 아닙니다.",
        },
    )
    print(f"기본 전사 저장: {OUT / 'transcript.txt'}", flush=True)
