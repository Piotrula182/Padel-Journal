"""Wejście i wyjście API nagrań. Osobno od modeli SQLAlchemy."""

import uuid
from datetime import datetime
from typing import Annotated, Any, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from padel_api.models import AnalysisJobStatus, VideoStatus
from padel_api.storage import MAX_PARTS, MAX_VIDEO_BYTES

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
NoteBody = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5000)]
PositionMs = Annotated[int, Field(ge=0, le=24 * 3600 * 1000)]


class QuotaOut(BaseModel):
    used_bytes: int
    quota_bytes: int
    max_file_bytes: int = MAX_VIDEO_BYTES


class UploadCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    filename: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
    content_type: Annotated[str, StringConstraints(pattern=r"^video/[A-Za-z0-9.+-]+$", max_length=100)]
    size_bytes: Annotated[int, Field(gt=0, le=MAX_VIDEO_BYTES)]
    title: Title | None = None


class UploadOut(BaseModel):
    video_id: uuid.UUID
    part_size_bytes: int
    part_urls: list[str]
    expires_in: int


class PartIn(BaseModel):
    part_number: Annotated[int, Field(ge=1, le=MAX_PARTS)]
    etag: Annotated[str, StringConstraints(min_length=1, max_length=200)]


class UploadComplete(BaseModel):
    model_config = ConfigDict(extra="forbid")

    parts: Annotated[list[PartIn], Field(min_length=1, max_length=MAX_PARTS)]

    @model_validator(mode="after")
    def _unique_parts(self) -> Self:
        numbers = [p.part_number for p in self.parts]
        if len(set(numbers)) != len(numbers):
            raise ValueError("duplicate part_number")
        return self


class VideoUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Title | None = None


class NoteCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    body: NoteBody
    position_ms: PositionMs | None = None


class NoteUpdate(BaseModel):
    """Częściowa zmiana. `position_ms: null` odpina notatkę od momentu w filmie."""

    model_config = ConfigDict(extra="forbid")

    body: NoteBody | None = None
    position_ms: PositionMs | None = None


class NoteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    video_id: uuid.UUID
    position_ms: int | None
    body: str
    created_at: datetime
    updated_at: datetime


class VideoOut(BaseModel):
    id: uuid.UUID
    title: str | None
    original_name: str | None
    content_type: str
    size_bytes: int
    duration_ms: int | None
    status: VideoStatus
    created_at: datetime
    notes_count: int
    analysis_status: AnalysisJobStatus | None


class HighlightOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    start_ms: int
    end_ms: int
    type: str
    score: float | None
    is_favorite: bool


class AnalysisOut(BaseModel):
    status: AnalysisJobStatus
    provider: str
    error: str | None
    completed_at: datetime | None
    highlights: list[HighlightOut]
    stats: dict[str, Any] | None


class VideoDetail(VideoOut):
    playback_url: str | None  # krótko żyjący presigned GET; None, dopóki upload się nie skończył
    playback_expires_in: int | None
    analysis: AnalysisOut | None
    notes: list[NoteOut]
