"""서비스 백엔드에 전달할 fusion 도메인 계약 직렬화."""

SCHEMA_VERSION = "1.0"
_SETTING_FIELDS = {
    "analysis_unit": "analysis_unit",
    "speech_unit": "speech_unit",
    "threshold": "threshold",
    "yamnet": "yamnet_available",
    "audio_unit": "audio_unit",
    "audio_threshold": "audio_threshold",
}


def _format_time(milliseconds):
    hours, remainder = divmod(milliseconds, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    seconds, millis = divmod(remainder, 1_000)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}.{millis:03d}"


def _interval(row):
    start_ms, end_ms = row["start_ms"], row["end_ms"]
    return {
        "start_ms": start_ms,
        "end_ms": end_ms,
        "start_time": _format_time(start_ms),
        "end_time": _format_time(end_ms),
    }


def to_service_contract(result):
    """Raw fusion 결과를 원본 미디어 정보 없이 서비스 도메인 계약으로 변환한다."""
    settings = result.get("settings", {})
    candidates = [*result.get("events", []), *result.get("suppressed_events", [])]
    candidates.sort(key=lambda row: (
        row["start_ms"], row["end_ms"], row["shot_id"], row["event_type"],
    ))

    shots = []
    for shot in result.get("shots", []):
        shots.append({"shot_id": shot["shot_id"], **_interval(shot)})

    events = []
    for index, row in enumerate(candidates, 1):
        label = row["event_type"]
        threshold = settings.get(
            "audio_threshold" if label == "unverified_impact" else "threshold"
        )
        events.append({
            "event_id": f"E{index:04d}",
            "shot_id": row["shot_id"],
            "label": label,
            **_interval(row),
            "visual_score": row["visual_score"],
            "threshold": threshold,
            "evidence_status": row["evidence_status"],
            "audio_events": [
                {key: audio[key] for key in ("label", "start_ms", "end_ms", "score")}
                for audio in row.get("audio_events", [])
            ],
            "transcript": [
                {key: span[key] for key in ("start_ms", "end_ms", "text")}
                for span in row.get("transcript_span", [])
            ],
            "review_status": row.get("review_status", "pending"),
        })

    return {
        "schema_version": SCHEMA_VERSION,
        "shots": shots,
        "events": events,
        "settings": {
            output_key: settings[input_key]
            for input_key, output_key in _SETTING_FIELDS.items()
            if input_key in settings
        },
    }
