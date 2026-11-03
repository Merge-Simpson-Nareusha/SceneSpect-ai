"""JSON 저장·읽기와 시간 표기 공통 함수"""

import json


def save_json(path, value):
    """값을 수정하지 않고 UTF-8 JSON으로 저장함"""
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False),
        encoding="utf-8",
    )


def load_json(path):
    """저장된 JSON을 읽음"""
    return json.loads(path.read_text(encoding="utf-8"))


def format_timestamp(seconds):
    """초를 HH:MM:SS.mmm 형식으로 바꿈"""
    ms = round(seconds * 1000)
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02}.{ms:03}"
