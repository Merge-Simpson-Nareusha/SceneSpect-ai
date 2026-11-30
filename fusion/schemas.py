"""Response models published in OpenAPI; they mirror docs/handoff/261123-01-fusion-result.schema.json."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Open(BaseModel):
    model_config = ConfigDict(extra="allow")  # /v1 allows additive keys


class ErrorResponse(BaseModel):
    detail: str


class AnalysisJob(BaseModel):
    analysis_id: str
    status: Literal["queued", "running", "succeeded", "failed"]
    filename: str
    error_code: str | None = Field(None, description="analysis_failed | analysis_timeout")
    external_id: str | None = None
    callback_status: Literal["none", "pending", "delivered", "failed"]
    created_at: str
    updated_at: str
    status_url: str
    result_url: str


class Shot(Open):
    shot_id: str
    start_ms: int
    end_ms: int


class Window(Shot):
    score: float | None
    subclip_scores: list[float] | None = None


class SpeechSegment(Shot):
    text: str


class AudioPatch(Open):
    start_ms: int
    end_ms: int
    label: str
    score: float


class Event(Shot):
    event_type: Literal["physical_violence_candidate", "unverified_impact"]
    rule_ids: list[str]
    evidence_status: Literal["audio_supported", "visual_only", "audio_not_run", "audio_only_unverified"]
    visual_score: float | None
    audio_events: list[AudioPatch]
    transcript_span: list[SpeechSegment]
    review_status: Literal["pending"]


class AnalysisResult(Open):
    video: str
    duration_ms: int
    shots: list[Shot]
    windows: list[Window]
    decode_failed_windows: list[Window]
    events: list[Event]
    suppressed_events: list[Event]
    speech_segments: list[SpeechSegment]
    audio_patches: list[AudioPatch]
    audio_short_shots: list[str]
    settings: dict
    performance: dict
    worker_timing: dict


class Ready(BaseModel):
    status: Literal["ready"]
    video_backend: str | None
    video_model_sha256: str | None


class Capabilities(BaseModel):
    api_version: str
    result_schema_version: str
    video_backend: str | None
    video_model_sha256: str | None
    allowed_extensions: list[str]
    max_upload_bytes: int
    max_video_seconds: int
    max_pending: int
    callback_enabled: bool
