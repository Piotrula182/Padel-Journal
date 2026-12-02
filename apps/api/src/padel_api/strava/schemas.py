"""Schematy odpowiedzi naszego API dla modułu Strava (osobno od modeli SQLAlchemy)."""

import uuid
from datetime import datetime

from pydantic import BaseModel


class StravaConnectUrl(BaseModel):
    authorize_url: str


class StravaStatus(BaseModel):
    connected: bool
    athlete_name: str | None = None
    last_synced_at: datetime | None = None


class SyncResult(BaseModel):
    imported: int = 0
    updated: int = 0
    details_fetched: int = 0
    details_pending: int = 0
    # True, gdy przerwaliśmy przez limit zapytań Stravy; reszta dojdzie przy kolejnej synchronizacji
    rate_limited: bool = False


class GameOut(BaseModel):
    id: uuid.UUID
    strava_id: int
    name: str
    start_date_local: datetime
    elapsed_time_s: int
    calories: float | None
    average_heartrate: float | None
    max_heartrate: float | None


class GamesPage(BaseModel):
    items: list[GameOut]
    total: int


class Totals(BaseModel):
    games: int
    total_time_s: int
    avg_time_s: int | None
    # Suma tylko ze znanych wartości; games_with_calories mówi, z ilu gier
    total_calories: float
    games_with_calories: int
    avg_heartrate: float | None
    max_heartrate: float | None


class MonthSummary(BaseModel):
    month: int  # 1–12
    games: int
    total_time_s: int
    total_calories: float


class Dashboard(BaseModel):
    year: int
    available_years: list[int]
    totals: Totals
    months: list[MonthSummary]
    all_time_games: int
    all_time_time_s: int
