"""Fusion service payload HTTP endpoint and validation models."""

import re
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field, root_validator, validator


class ContractModel(BaseModel):
    class Config:
        extra = "forbid"


class MillisecondInterval(ContractModel):
    start_ms: int = Field(ge=0)
    end_ms: int = Field(ge=1)

    @root_validator(skip_on_failure=True)
    def end_after_start(cls, values):
        if values["end_ms"] <= values["start_ms"]:
            raise ValueError("end_ms must be greater than start_ms")
        return values


class Interval(MillisecondInterval):
    start_time: str
    end_time: str

    @validator("start_time", "end_time")
    def valid_display_time(cls, value):
        if not re.fullmatch(r"[0-9]{2,}:[0-5][0-9]:[0-5][0-9]\.[0-9]{3}", value):
            raise ValueError("time must use HH:MM:SS.mmm format")
        return value


class Shot(Interval):
    shot_id: str


class AudioEvent(MillisecondInterval):
    label: str
    score: float = Field(ge=0, le=1)


class Transcript(MillisecondInterval):
    text: str


class Event(Interval):
    event_id: str
    shot_id: str
    label: Literal["physical_violence_candidate", "unverified_impact"]
    visual_score: float | None = Field(ge=0, le=1)
    threshold: float = Field(ge=0, le=1)
    evidence_status: Literal[
        "audio_not_run", "audio_supported", "visual_only", "audio_only_unverified"
    ]
    audio_events: list[AudioEvent]
    transcript: list[Transcript]
    review_status: Literal["pending"]


class Settings(ContractModel):
    analysis_unit: Literal["shot"]
    speech_unit: Literal["shot"]
    threshold: float = Field(ge=0, le=1)
    yamnet_available: bool
    audio_unit: Literal["shot", "whole"] | None = None
    audio_threshold: float | None = Field(default=None, ge=0, le=1)


class FusionServicePayload(ContractModel):
    schema_version: Literal["1.0"]
    shots: list[Shot]
    events: list[Event]
    settings: Settings

    @root_validator(skip_on_failure=True)
    def events_reference_shots(cls, values):
        shots = {shot.shot_id: shot for shot in values["shots"]}
        for event in values["events"]:
            shot = shots.get(event.shot_id)
            if shot is None:
                raise ValueError(f"unknown shot_id: {event.shot_id}")
            if event.start_ms < shot.start_ms or event.end_ms > shot.end_ms:
                raise ValueError(f"event {event.event_id} falls outside its shot")
        return values


class FusionValidationResponse(ContractModel):
    valid: Literal[True]
    event_count: int = Field(ge=0)


router = APIRouter(prefix="/fusion", tags=["Fusion"])


@router.post(
    "/results/validate",
    summary="Fusion 서비스 payload 검증",
    description=(
        "`fusion.run --contract-out`이 생성한 payload v1.0을 검증합니다. "
        "검증 결과는 저장하지 않습니다."
    ),
)
async def validate_fusion_result(
    payload: FusionServicePayload,
) -> FusionValidationResponse:
    return FusionValidationResponse(valid=True, event_count=len(payload.events))
