"""전사 원문을 TXT와 SRT로 저장함"""

from .utils import format_timestamp


def export_transcript(result, out_dir, name):
    """텍스트를 교정하거나 요약하지 않고 모델 원문을 그대로 저장함"""
    (out_dir / f"{name}.txt").write_text(result["text"], encoding="utf-8")
    cues = []
    for index, segment in enumerate(result["segments"], 1):
        start = format_timestamp(segment["start"]).replace(".", ",")
        end = format_timestamp(segment["end"]).replace(".", ",")
        cues.append(f"{index}\n{start} --> {end}\n{segment['text'].strip()}\n")
    (out_dir / f"{name}.srt").write_text("\n".join(cues), encoding="utf-8")
