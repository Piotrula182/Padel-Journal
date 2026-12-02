"""Schematy wejścia/wyjścia API wyników (osobno od modeli SQLAlchemy)."""

import uuid
from datetime import datetime
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from padel_api.models import CourtSide, MatchScoring, Team, TournamentFormat

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]
Notes = Annotated[str, StringConstraints(max_length=5000)]

# --- Gracze ---


class PlayerIn(BaseModel):
    name: Name


class PlayerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    is_self: bool


# --- Turnieje ---


class TournamentIn(BaseModel):
    id: uuid.UUID | None = Field(
        default=None, description="Opcjonalne ID od klienta: powtórzony POST nie tworzy duplikatu."
    )
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    format: TournamentFormat
    played_at: datetime
    location: ShortText | None = None
    points_per_match: int | None = Field(default=None, ge=1, le=200)
    notes: Notes | None = None


class TournamentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    format: TournamentFormat
    played_at: datetime
    location: str | None
    points_per_match: int | None
    notes: str | None


# --- Mecze ---


class SetScore(BaseModel):
    a: int = Field(ge=0, le=99)
    b: int = Field(ge=0, le=99)

    @model_validator(mode="after")
    def _no_tie(self) -> Self:
        if self.a == self.b:
            raise ValueError("set nie może zakończyć się remisem")
        return self


def _opposite(side: CourtSide) -> CourtSide:
    return CourtSide.RIGHT if side is CourtSide.LEFT else CourtSide.LEFT


class MatchPlayerIn(BaseModel):
    player_id: uuid.UUID
    team: Team
    side: CourtSide | None = Field(default=None, description="Strona kortu; null = nie wiadomo.")


class MatchIn(BaseModel):
    id: uuid.UUID | None = Field(
        default=None, description="Opcjonalne ID od klienta: powtórzony POST nie tworzy duplikatu."
    )
    tournament_id: uuid.UUID | None = None
    played_at: datetime
    scoring: MatchScoring
    sets: list[SetScore] | None = Field(default=None, min_length=1, max_length=5)
    points_a: int | None = Field(default=None, ge=0, le=999)
    points_b: int | None = Field(default=None, ge=0, le=999)
    round_no: int | None = Field(default=None, ge=1, le=99)
    location: ShortText | None = None
    notes: Notes | None = None
    players: list[MatchPlayerIn] = Field(min_length=4, max_length=4)

    @model_validator(mode="after")
    def _check(self) -> Self:
        if self.scoring is MatchScoring.SETS:
            if not self.sets or self.points_a is not None or self.points_b is not None:
                raise ValueError("dla scoring=sets podaj sets (bez punktów)")
        elif self.points_a is None or self.points_b is None or self.sets is not None:
            raise ValueError("dla scoring=points podaj points_a i points_b (bez setów)")

        if len({p.player_id for p in self.players}) != 4:
            raise ValueError("każdy z 4 graczy musi być inny")
        for team in Team:
            members = [p for p in self.players if p.team is team]
            if len(members) != 2:
                raise ValueError("każda drużyna ma dokładnie 2 graczy")
            first, second = members
            if first.side is not None and first.side == second.side:
                raise ValueError("dwóch graczy jednej drużyny nie może stać po tej samej stronie")
            # Znana strona jednego gracza wyznacza stronę partnera (w drużynie są dwie osoby).
            if first.side is None and second.side is not None:
                first.side = _opposite(second.side)
            elif second.side is None and first.side is not None:
                second.side = _opposite(first.side)
        return self


class MatchPlayerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    player_id: uuid.UUID
    team: Team
    side: CourtSide | None


class MatchOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    tournament_id: uuid.UUID | None
    played_at: datetime
    scoring: MatchScoring
    sets: list[SetScore] | None
    points_a: int | None
    points_b: int | None
    round_no: int | None
    location: str | None
    notes: str | None
    players: list[MatchPlayerOut]
    winner: Team | None = Field(description="Zwycięska drużyna wyliczona z wyniku; null = remis.")


# --- Statystyki ---


class RecordOut(BaseModel):
    """Bilans policzony wprost z zapisanych meczów. Remis nie jest wygraną."""

    matches: int
    wins: int
    draws: int
    losses: int
    win_rate: float | None = Field(description="wins / matches; null gdy brak meczów.")
    win_rate_ci95_low: float | None = Field(description="Dolna granica 95% przedziału Wilsona.")
    win_rate_ci95_high: float | None = Field(description="Górna granica 95% przedziału Wilsona.")
    low_sample: bool = Field(description="Mniej meczów niż min_sample: wnioski mogą być przypadkowe.")
    sets_for: int
    sets_against: int
    games_for: int
    games_against: int
    points_for: int
    points_against: int


class SideOut(BaseModel):
    side: CourtSide | None
    record: RecordOut


class PlayerRefOut(BaseModel):
    player_id: uuid.UUID
    name: str


class PartnerOut(BaseModel):
    partner: PlayerRefOut
    record: RecordOut


class PartnerSideOut(BaseModel):
    partner: PlayerRefOut
    side: CourtSide | None = Field(description="Strona badanego gracza (partner stał po drugiej).")
    record: RecordOut


class OpponentOut(BaseModel):
    opponent: PlayerRefOut
    record: RecordOut


class OpponentPairOut(BaseModel):
    opponents: list[PlayerRefOut]
    record: RecordOut


class PlayerStatsOut(BaseModel):
    player: PlayerRefOut
    min_sample: int
    overall: RecordOut
    by_side: list[SideOut]
    by_partner: list[PartnerOut]
    by_partner_and_side: list[PartnerSideOut]
    by_opponent: list[OpponentOut]
    by_opponent_pair: list[OpponentPairOut]


class PairArrangementOut(BaseModel):
    left: PlayerRefOut | None
    right: PlayerRefOut | None
    record: RecordOut


class PairOut(BaseModel):
    players: list[PlayerRefOut]
    record: RecordOut
    arrangements: list[PairArrangementOut] = Field(description="Bilans wg ustawienia (kto po lewej).")


class PairsOut(BaseModel):
    min_sample: int
    pairs: list[PairOut]


class LeaderboardRowOut(BaseModel):
    player: PlayerRefOut
    record: RecordOut


class LeaderboardOut(BaseModel):
    min_sample: int
    rows: list[LeaderboardRowOut]


class StandingOut(BaseModel):
    player: PlayerRefOut
    record: RecordOut


class TournamentDetailOut(BaseModel):
    tournament: TournamentOut
    matches: list[MatchOut]
    standings: list[StandingOut] = Field(
        description="Ranking: suma punktów (americano) lub wygrane, potem bilans gemów/punktów."
    )
