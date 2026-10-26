"""공통 JSON 저장·시간 표기·URL 시작 시간 해석."""

import json
import re
from urllib.parse import parse_qs, urlparse


def get_start_seconds(url):
    """URL의 t/start 값을 초로 바꿉니다. 시작 시간이 없으면 0초입니다."""
    p = urlparse(url)
    q = parse_qs(p.query)
    f = parse_qs(p.fragment)
    value = (q.get("t") or q.get("start") or f.get("t") or ["0"])[0]
    if re.fullmatch(r"\d+(?:\.\d+)?s?", value):
        return float(value.rstrip("s"))
    match = re.fullmatch(r"(?:(\d+)h)?(?:(\d+)m)?(?:(\d+(?:\.\d+)?)s)?", value)
    if not match or not any(match.groups()):
        raise ValueError(f"해석할 수 없는 시작 시간입니다: {value}")
    return sum(
        float(n or 0) * factor for n, factor in zip(match.groups(), (3600, 60, 1))
    )


def save_json(path, value):
    """원문과 결과 값을 수정하지 않고 UTF-8 JSON으로 저장합니다."""
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False),
        encoding="utf-8",
    )


def load_json(path):
    """저장된 실험 결과 JSON을 읽습니다."""
    return json.loads(path.read_text(encoding="utf-8"))


def format_timestamp(seconds):
    """초를 영상 시간 표기 HH:MM:SS.mmm으로 바꿉니다."""
    ms = round(seconds * 1000)
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02}.{ms:03}"
