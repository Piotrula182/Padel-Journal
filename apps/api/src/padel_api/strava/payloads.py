"""Schematy odpowiedzi API Stravy (walidacja wejścia z zewnątrz). Tylko pola, których używamy."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class _StravaModel(BaseModel):
    model_config = ConfigDict(extra="ignore")


class StravaAthlete(_StravaModel):
    id: int
    firstname: str | None = None
    lastname: str | None = None

    @property
    def display_name(self) -> str | None:
        name = " ".join(p for p in (self.firstname, self.lastname) if p)
        return name or None


class StravaTokenResponse(_StravaModel):
    access_token: str
    refresh_token: str
    expires_at: int
    athlete: StravaAthlete | None = None  # tylko przy wymianie kodu


class StravaSummaryActivity(_StravaModel):
    id: int
    name: str = ""
    sport_type: str
    start_date: datetime
    start_date_local: datetime
    elapsed_time: int
    moving_time: int
    average_heartrate: float | None = None
    max_heartrate: float | None = None


class StravaDetailedActivity(StravaSummaryActivity):
    calories: float | None = None


class StravaWebhookEvent(_StravaModel):
    """Zdarzenie webhooka Stravy (https://developers.strava.com/docs/webhooks/)."""

    object_type: Literal["activity", "athlete"]
    object_id: int
    aspect_type: Literal["create", "update", "delete"]
    owner_id: int
    subscription_id: int
    event_time: int
    updates: dict[str, str] = Field(default_factory=dict)

    @property
    def event_id(self) -> str:
        return f"{self.object_type}:{self.object_id}:{self.aspect_type}:{self.event_time}"
