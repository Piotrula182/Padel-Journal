"""Nasz, niezależny od dostawcy format wyniku analizy."""

import enum
from typing import Any, Self

from pydantic import BaseModel, Field, HttpUrl, model_validator


class HighlightType(enum.StrEnum):
    WINNER = "winner"
    RALLY = "rally"
    SMASH = "smash"
    VOLLEY = "volley"
    LOB = "lob"
    ERROR = "error"
    OTHER = "other"


class Highlight(BaseModel):
    start_ms: int = Field(ge=0)
    end_ms: int = Field(gt=0)
    type: HighlightType
    score: float | None = Field(default=None, ge=0, le=1)  # "atrakcyjność" 0–1, jeśli usługa ją zwraca
    clip_url: HttpUrl | None = None  # gotowy klip po stronie usługi; kopiujemy go do R2

    @model_validator(mode="after")
    def _check_range(self) -> Self:
        if self.end_ms <= self.start_ms:
            raise ValueError("end_ms must be greater than start_ms")
        return self


class MatchStats(BaseModel):
    schema_version: int = Field(gt=0)
    data: dict[str, Any]


class AnalysisResult(BaseModel):
    highlights: list[Highlight]
    stats: MatchStats
    raw: Any = None  # surowa odpowiedź usługi, do debugowania i ponownego mapowania


class ProviderStatus(enum.StrEnum):
    SUBMITTED = "submitted"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class WebhookEvent(BaseModel):
    event_id: str = Field(min_length=1)  # unikalny ID zdarzenia; idempotencja w tabeli webhook_events
    external_id: str = Field(min_length=1)
    status: ProviderStatus
    error: str | None = None
