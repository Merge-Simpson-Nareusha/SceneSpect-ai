"""문장 배치·문자 유사도·비교표 표시."""

from difflib import SequenceMatcher
from html import escape
import re
import unicodedata

from utils import save_json

from config import (
    NAMES,
    OUT,
)


def normalize_text(text):
    """유사도 계산에만 쓰는 문자열입니다. 저장된 전사 원문은 바꾸지 않습니다."""
    return "".join(
        c for c in unicodedata.normalize("NFKC", text).lower() if c.isalnum()
    )


def calculate_similarity(a, b):
    """정답 정확도가 아닌, 양방향 문자 배열 유사도를 계산합니다."""
    a, b = normalize_text(a), normalize_text(b)
    return (
        100
        * (
            SequenceMatcher(None, a, b, autojunk=False).ratio()
            + SequenceMatcher(None, b, a, autojunk=False).ratio()
        )
        / 2
    )


def split_sentences(key, result):
    """원래 구간을 보존하면서 표에 배치할 문장·발화 묶음을 만듭니다."""
    if key == "B":
        # 원문과 정렬 시간을 바꾸지 않고, 비교용 문장 경계만 추정합니다.
        full = result["text"]
        words = result["words"]
        assert normalize_text(full) == normalize_text(
            "".join(w["text"] for w in words)
        ), "전사 원문과 ForcedAligner 토큰의 문자가 일치하지 않습니다."
        positions, position = [], 0
        for w in words:
            n = len(normalize_text(w["text"]))
            positions.append((position, position + n, w))
            position += n
        # 종결어미처럼 보이는 목록 단어(예: "좋아요 댓글 구독")는 자르지 않습니다.
        # 문장부호와 실제 정렬 토큰 사이의 긴 휴지를 사용하며, 원래 어절 사이에서만 나눕니다.
        pauses = {
            hi
            for (_, hi, word), (_, _, following) in zip(positions, positions[1:])
            if following["start"] - word["end"] >= 0.65
        }
        cuts = {match.end() for match in re.finditer(r"[.!?。！？]+(?=\s|$)", full)}
        position = 0
        for match in re.finditer(r"\S+", full):
            position += len(normalize_text(match.group()))
            if position in pauses:
                cuts.add(match.end())
        cuts.add(len(full))
        answer, raw_start, position = [], 0, 0
        for raw_end in sorted(cuts):
            text = full[raw_start:raw_end]
            end = position + len(normalize_text(text))
            selected = [w for lo, hi, w in positions if hi > position and lo < end]
            if selected:
                answer.append(
                    dict(start=selected[0]["start"], end=selected[-1]["end"], text=text)
                )
            elif answer:
                answer[-1]["text"] += text
            raw_start, position = raw_end, end
        assert "".join(item["text"] for item in answer) == full
        return answer
    answer, pending = [], []
    segments = result["segments"]
    for i, s in enumerate(segments):
        pending.append(s)
        text = "".join(x["text"] for x in pending)
        final = i == len(segments) - 1
        pause = not final and segments[i + 1]["start"] - s["end"] >= 0.65
        ending = re.search(
            r"[.!?。！？]$|(?:습니다|습니까|세요|어요|아요|해요|이에요|예요|네요|거든요|잖아요|다|죠|까요)\s*$",
            text,
        )
        if final or pause or ending:
            answer.append(
                dict(start=pending[0]["start"], end=pending[-1]["end"], text=text)
            )
            pending = []
    return answer


def build_comparison_rows(results):
    """시간 겹침을 기준으로 각 문장을 한 번씩만 비교 행에 배치합니다."""
    utterances = {key: split_sentences(key, value) for key, value in results.items()}
    anchor = next((key for key in ("A", "C", "B") if utterances[key]), None)
    if anchor is None:
        save_json(
            OUT / "comparison_sentences.json", dict(utterances=utterances, rows=[])
        )
        return []
    rows = [
        {key: [s] if key == anchor else [] for key in NAMES} for s in utterances[anchor]
    ]
    for key in (key for key in NAMES if key != anchor):
        for s in utterances[key]:

            def score(row):
                a = row[anchor][0]
                overlap = max(0, min(s["end"], a["end"]) - max(s["start"], a["start"]))
                return overlap, -abs((s["start"] + s["end"]) - (a["start"] + a["end"]))

            max(rows, key=score)[key].append(s)
    # 문장 전체가 표의 한 행에만 들어갔는지 확인합니다.
    assert all(sum(len(row[k]) for row in rows) == len(utterances[k]) for k in NAMES)
    save_json(OUT / "comparison_sentences.json", dict(utterances=utterances, rows=rows))
    return rows


def format_table_cell(items):
    """시간은 별도 열에 두고, 전사 셀은 줄바꿈 태그 없는 원문으로 표시합니다."""
    if not items:
        return "—"
    text = "".join(item["text"] for item in items)
    text = re.sub(r"([\\`*_\[\]])", r"\\\1", text)
    return escape(text, quote=False).replace("|", "&#124;").replace("\n", " ").strip()


def get_text_differences(a, b, limit=3):
    """원래 문자열의 어절 범위를 인용합니다. 정확도나 누락을 판정하지 않습니다."""
    left, right = list(re.finditer(r"\S+", a)), list(re.finditer(r"\S+", b))
    matcher = SequenceMatcher(
        None, [m.group() for m in left], [m.group() for m in right], autojunk=False
    )
    result = []
    for tag, i, j, k, l in matcher.get_opcodes():
        if tag == "equal":
            continue
        before = a[left[i].start() : left[j - 1].end()] if i < j else "∅"
        after = b[right[k].start() : right[l - 1].end()] if k < l else "∅"
        result.append((before, after))
        if len(result) >= limit:
            break
    return result


def get_difference_summary(row):
    """원문은 그대로 두고, 표의 차이점 열만 짧게 요약합니다."""
    labels = {"A": "Whisper", "B": "Qwen", "C": "Whisper+VAD"}
    missing = [labels[key] for key in NAMES if not row[key]]
    if missing:
        return "·".join(missing) + " 문장 배정 없음; 이웃 행과 함께 확인"

    texts = {
        key: normalize_text("".join(item["text"] for item in row[key])) for key in NAMES
    }
    if len(set(texts.values())) == 1:
        return "세 결과 일치(공백·문장부호 제외)"
    if texts["A"] == texts["C"]:
        return "Whisper 두 결과 일치; Qwen과 차이"
    if texts["A"] == texts["B"]:
        return "Whisper·Qwen 일치; VAD 결과와 차이"
    if texts["B"] == texts["C"]:
        return "Qwen·VAD 결과 일치; Whisper와 차이"
    return "세 결과 차이; 표기·문장 분할·원음 확인 필요"
