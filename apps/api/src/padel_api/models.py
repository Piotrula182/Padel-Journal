"""Model danych. Zmiany tylko przez migracje Alembic (`alembic revision --autogenerate`)."""

import enum
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    MetaData,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

# JSONB w Postgresie, zwykły JSON w SQLite (testy).
JsonType = JSON().with_variant(JSONB(), "postgresql")

NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


def _enum(cls: type[enum.Enum], name: str) -> Enum:
    return Enum(cls, name=name, values_callable=lambda e: [m.value for m in e])


# Domyślny limit miejsca na nagrania (decyzja Piotra 2026-12-02: 5 GB; darmowy próg R2 to 10 GB łącznie).
DEFAULT_STORAGE_QUOTA_BYTES = 5 * 1024**3


class User(TimestampMixin, Base):
    """Użytkownik. Pola logowania (hasło/OAuth) dojdą razem z modułem auth."""

    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(320), unique=True)
    name: Mapped[str | None] = mapped_column(String(200))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    # Limit miejsca na nagrania (darmowa aplikacja dla wielu osób)
    storage_quota_bytes: Mapped[int] = mapped_column(BigInteger, default=DEFAULT_STORAGE_QUOTA_BYTES)


class JournalEntryType(enum.StrEnum):
    MATCH = "match"
    TRAINING = "training"


class JournalEntry(TimestampMixin, Base):
    __tablename__ = "journal_entries"
    __table_args__ = (Index("ix_journal_entries_user_played", "user_id", "played_at"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    type: Mapped[JournalEntryType] = mapped_column(_enum(JournalEntryType, "journal_entry_type"))
    played_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    location: Mapped[str | None] = mapped_column(String(200))
    partner: Mapped[str | None] = mapped_column(String(200))
    opponents: Mapped[list[str] | None] = mapped_column(JsonType)
    score: Mapped[str | None] = mapped_column(String(100))  # np. "6-4 3-6 7-5"
    notes: Mapped[str | None] = mapped_column(Text)
    rating: Mapped[int | None] = mapped_column(SmallInteger)  # samoocena 1–5


class VideoStatus(enum.StrEnum):
    UPLOADING = "uploading"
    UPLOADED = "uploaded"
    FAILED = "failed"
    DELETED = "deleted"


class Video(TimestampMixin, Base):
    __tablename__ = "videos"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    journal_entry_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("journal_entries.id", ondelete="SET NULL"), index=True
    )
    title: Mapped[str | None] = mapped_column(String(200))
    storage_key: Mapped[str] = mapped_column(String(500), unique=True)
    upload_id: Mapped[str | None] = mapped_column(String(500))  # multipart upload w R2
    original_name: Mapped[str | None] = mapped_column(String(500))
    content_type: Mapped[str] = mapped_column(String(100))
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    duration_ms: Mapped[int | None] = mapped_column(Integer)
    thumbnail_key: Mapped[str | None] = mapped_column(String(500))
    status: Mapped[VideoStatus] = mapped_column(
        _enum(VideoStatus, "video_status"), default=VideoStatus.UPLOADING
    )


class VideoNote(TimestampMixin, Base):
    """Notatka użytkownika do nagrania, opcjonalnie przypięta do momentu w filmie."""

    __tablename__ = "video_notes"
    __table_args__ = (Index("ix_video_notes_video_position", "video_id", "position_ms"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    video_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("videos.id", ondelete="CASCADE"))
    # Właściciel zapisany wprost, żeby każde zapytanie mogło filtrować po user_id.
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    position_ms: Mapped[int | None] = mapped_column(Integer)  # None = notatka do całego nagrania
    body: Mapped[str] = mapped_column(Text)


class AnalysisJobStatus(enum.StrEnum):
    QUEUED = "queued"
    SUBMITTED = "submitted"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELED = "canceled"


class AnalysisJob(TimestampMixin, Base):
    __tablename__ = "analysis_jobs"
    __table_args__ = (UniqueConstraint("provider", "external_id", name="uq_analysis_jobs_provider_external"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    video_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("videos.id", ondelete="CASCADE"), index=True)
    provider: Mapped[str] = mapped_column(String(50))
    provider_version: Mapped[str] = mapped_column(String(50))
    external_id: Mapped[str | None] = mapped_column(String(200))
    status: Mapped[AnalysisJobStatus] = mapped_column(
        _enum(AnalysisJobStatus, "analysis_job_status"), default=AnalysisJobStatus.QUEUED, index=True
    )
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str | None] = mapped_column(Text)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Highlight(TimestampMixin, Base):
    __tablename__ = "highlights"
    # Idempotentny import: ten sam fragment z tego samego joba zapisuje się tylko raz.
    __table_args__ = (
        UniqueConstraint("analysis_job_id", "start_ms", "end_ms", name="uq_highlights_job_range"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    analysis_job_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("analysis_jobs.id", ondelete="CASCADE"))
    video_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("videos.id", ondelete="CASCADE"), index=True)
    start_ms: Mapped[int] = mapped_column(Integer)
    end_ms: Mapped[int] = mapped_column(Integer)
    type: Mapped[str] = mapped_column(String(50))
    score: Mapped[float | None] = mapped_column(Float)
    clip_key: Mapped[str | None] = mapped_column(String(500))
    is_favorite: Mapped[bool] = mapped_column(Boolean, default=False)


class MatchStats(TimestampMixin, Base):
    __tablename__ = "match_stats"

    analysis_job_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("analysis_jobs.id", ondelete="CASCADE"), primary_key=True
    )
    schema_version: Mapped[int] = mapped_column(Integer)
    data: Mapped[dict[str, Any]] = mapped_column(JsonType)


class WebhookEvent(Base):
    __tablename__ = "webhook_events"
    __table_args__ = (UniqueConstraint("provider", "event_id", name="uq_webhook_events_provider_event"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    provider: Mapped[str] = mapped_column(String(50))
    event_id: Mapped[str] = mapped_column(String(200))
    payload: Mapped[dict[str, Any]] = mapped_column(JsonType)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


# --- Wyniki meczów i turniejów (analiza składów) ---
# Gracze to lista prowadzona przez użytkownika; nie muszą mieć kont w aplikacji.


class Player(TimestampMixin, Base):
    __tablename__ = "players"
    __table_args__ = (
        UniqueConstraint("user_id", "name", name="uq_players_user_name"),
        # Każdy użytkownik ma dokładnie jednego gracza „siebie” (domyślny obiekt statystyk).
        Index(
            "uq_players_user_self",
            "user_id",
            unique=True,
            postgresql_where=text("is_self"),
            sqlite_where=text("is_self"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    is_self: Mapped[bool] = mapped_column(Boolean, default=False)


class TournamentFormat(enum.StrEnum):
    AMERICANO = "americano"
    MEXICANO = "mexicano"
    OTHER = "other"


class Tournament(TimestampMixin, Base):
    __tablename__ = "tournaments"
    __table_args__ = (Index("ix_tournaments_user_played", "user_id", "played_at"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(200))
    format: Mapped[TournamentFormat] = mapped_column(_enum(TournamentFormat, "tournament_format"))
    played_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    location: Mapped[str | None] = mapped_column(String(200))
    points_per_match: Mapped[int | None] = mapped_column(SmallInteger)  # np. 24 lub 32 w americano
    notes: Mapped[str | None] = mapped_column(Text)


class MatchScoring(enum.StrEnum):
    SETS = "sets"  # klasyczny mecz: sety i gemy
    POINTS = "points"  # americano/mexicano: punkty w meczu


class Match(TimestampMixin, Base):
    __tablename__ = "matches"
    __table_args__ = (Index("ix_matches_user_played", "user_id", "played_at"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    tournament_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tournaments.id", ondelete="CASCADE"), index=True
    )
    played_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    scoring: Mapped[MatchScoring] = mapped_column(_enum(MatchScoring, "match_scoring"))
    # scoring=sets: [{"a": 6, "b": 4}, ...]; scoring=points: points_a/points_b
    sets: Mapped[list[dict[str, int]] | None] = mapped_column(JsonType)
    points_a: Mapped[int | None] = mapped_column(SmallInteger)
    points_b: Mapped[int | None] = mapped_column(SmallInteger)
    round_no: Mapped[int | None] = mapped_column(SmallInteger)
    location: Mapped[str | None] = mapped_column(String(200))
    notes: Mapped[str | None] = mapped_column(Text)

    players: Mapped[list["MatchPlayer"]] = relationship(
        back_populates="match", cascade="all, delete-orphan", lazy="selectin"
    )


class Team(enum.StrEnum):
    A = "a"
    B = "b"


class CourtSide(enum.StrEnum):
    LEFT = "left"  # lewa strona (rewers dla praworęcznych)
    RIGHT = "right"  # prawa strona (forhend)


class MatchPlayer(Base):
    __tablename__ = "match_players"
    # Na jednej stronie kortu w danej drużynie stoi jedna osoba (NULL = strona nieznana).
    __table_args__ = (UniqueConstraint("match_id", "team", "side", name="uq_match_players_team_side"),)

    match_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("matches.id", ondelete="CASCADE"), primary_key=True
    )
    player_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("players.id", ondelete="RESTRICT"), primary_key=True, index=True
    )
    team: Mapped[Team] = mapped_column(_enum(Team, "match_team"))
    side: Mapped[CourtSide | None] = mapped_column(_enum(CourtSide, "court_side"))

    match: Mapped[Match] = relationship(back_populates="players")


class StravaConnection(TimestampMixin, Base):
    """Połączenie konta użytkownika ze Stravą (OAuth). Tokeny zaszyfrowane (Fernet, STRAVA_TOKEN_KEY)."""

    __tablename__ = "strava_connections"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    athlete_id: Mapped[int] = mapped_column(BigInteger, unique=True)
    athlete_name: Mapped[str | None] = mapped_column(String(200))
    scope: Mapped[str] = mapped_column(String(200))
    access_token_enc: Mapped[str] = mapped_column(Text)
    refresh_token_enc: Mapped[str] = mapped_column(Text)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # Granica importu przyrostowego: start najnowszej zaimportowanej aktywności (parametr `after`)
    synced_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class StravaActivity(TimestampMixin, Base):
    """Gra padla zaimportowana ze Stravy. Widoczna tylko dla właściciela (umowa API Stravy)."""

    __tablename__ = "strava_activities"
    __table_args__ = (Index("ix_strava_activities_user_start", "user_id", "start_date"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    # Idempotentny import: jedna aktywność Stravy = jeden wiersz
    strava_id: Mapped[int] = mapped_column(BigInteger, unique=True)
    name: Mapped[str] = mapped_column(String(300))
    sport_type: Mapped[str] = mapped_column(String(50))
    start_date: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # Czas lokalny zawodnika bez strefy (tak zwraca Strava); po nim grupujemy miesiące
    start_date_local: Mapped[datetime] = mapped_column(DateTime(timezone=False))
    elapsed_time_s: Mapped[int] = mapped_column(Integer)
    moving_time_s: Mapped[int] = mapped_column(Integer)
    # Kalorie są tylko w szczegółach aktywności (osobne zapytanie), więc mogą dojść później
    calories: Mapped[float | None] = mapped_column(Float)
    average_heartrate: Mapped[float | None] = mapped_column(Float)
    max_heartrate: Mapped[float | None] = mapped_column(Float)
    details_fetched: Mapped[bool] = mapped_column(Boolean, default=False)
