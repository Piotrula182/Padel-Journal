"""Deterministyczne statystyki składów liczone wyłącznie z zapisanych wyników.

Żadnych modeli predykcyjnych ani generowanych wniosków: każdy liczba to zliczenie meczów
spełniających warunek. Niepewność pokazujemy uczciwie: liczba meczów, 95% przedział Wilsona
dla odsetka wygranych i flaga `low_sample` poniżej `MIN_SAMPLE` meczów.
"""

import math
import uuid
from collections import defaultdict
from collections.abc import Callable, Hashable, Iterable
from dataclasses import dataclass, field

from padel_api.models import CourtSide, MatchScoring, Team

MIN_SAMPLE = 10
_Z95 = 1.959963984540054


@dataclass(frozen=True)
class Slot:
    player_id: uuid.UUID
    team: Team
    side: CourtSide | None


@dataclass(frozen=True)
class MatchRecord:
    """Mecz w postaci potrzebnej do statystyk (niezależnej od bazy)."""

    id: uuid.UUID
    scoring: MatchScoring
    slots: tuple[Slot, ...]
    sets: tuple[tuple[int, int], ...] = ()
    points: tuple[int, int] | None = None
    tournament_id: uuid.UUID | None = None

    def team_of(self, player_id: uuid.UUID) -> Team | None:
        return next((s.team for s in self.slots if s.player_id == player_id), None)

    def members(self, team: Team) -> list[Slot]:
        return [s for s in self.slots if s.team is team]


def winner(
    scoring: MatchScoring, sets: Iterable[tuple[int, int]], points: tuple[int, int] | None
) -> Team | None:
    """Zwycięzca z wyniku: więcej wygranych setów albo więcej punktów; równo = remis (None)."""
    if scoring is MatchScoring.SETS:
        sets = list(sets)
        a = sum(1 for x, y in sets if x > y)
        b = sum(1 for x, y in sets if y > x)
    else:
        if points is None:
            return None
        a, b = points
    if a == b:
        return None
    return Team.A if a > b else Team.B


def _other(team: Team) -> Team:
    return Team.B if team is Team.A else Team.A


@dataclass
class Record:
    matches: int = 0
    wins: int = 0
    draws: int = 0
    losses: int = 0
    sets_for: int = 0
    sets_against: int = 0
    games_for: int = 0
    games_against: int = 0
    points_for: int = 0
    points_against: int = 0

    def add(self, match: MatchRecord, team: Team) -> None:
        self.matches += 1
        w = winner(match.scoring, match.sets, match.points)
        if w is None:
            self.draws += 1
        elif w is team:
            self.wins += 1
        else:
            self.losses += 1
        for a, b in match.sets:
            mine, theirs = (a, b) if team is Team.A else (b, a)
            self.games_for += mine
            self.games_against += theirs
            self.sets_for += int(mine > theirs)
            self.sets_against += int(theirs > mine)
        if match.points is not None:
            a, b = match.points
            mine, theirs = (a, b) if team is Team.A else (b, a)
            self.points_for += mine
            self.points_against += theirs

    @property
    def win_rate(self) -> float | None:
        return self.wins / self.matches if self.matches else None

    def wilson_ci95(self) -> tuple[float, float] | None:
        n = self.matches
        if n == 0:
            return None
        p = self.wins / n
        denom = 1 + _Z95**2 / n
        center = (p + _Z95**2 / (2 * n)) / denom
        half = _Z95 * math.sqrt(p * (1 - p) / n + _Z95**2 / (4 * n * n)) / denom
        return max(0.0, center - half), min(1.0, center + half)

    def as_dict(self, min_sample: int = MIN_SAMPLE) -> dict[str, object]:
        ci = self.wilson_ci95()
        return {
            "matches": self.matches,
            "wins": self.wins,
            "draws": self.draws,
            "losses": self.losses,
            "win_rate": self.win_rate,
            "win_rate_ci95_low": ci[0] if ci else None,
            "win_rate_ci95_high": ci[1] if ci else None,
            "low_sample": self.matches < min_sample,
            "sets_for": self.sets_for,
            "sets_against": self.sets_against,
            "games_for": self.games_for,
            "games_against": self.games_against,
            "points_for": self.points_for,
            "points_against": self.points_against,
        }


def sorted_groups[K: Hashable](groups: dict[K, Record]) -> list[tuple[K, Record]]:
    # Najpierw najwięcej meczów (najbardziej wiarygodne), potem odsetek wygranych; stabilnie po kluczu.
    return sorted(groups.items(), key=lambda kv: (-kv[1].matches, -(kv[1].win_rate or 0.0), str(kv[0])))


@dataclass
class PlayerBreakdown:
    overall: Record = field(default_factory=Record)
    by_side: dict[CourtSide | None, Record] = field(default_factory=lambda: defaultdict(Record))
    by_partner: dict[uuid.UUID, Record] = field(default_factory=lambda: defaultdict(Record))
    by_partner_and_side: dict[tuple[uuid.UUID, CourtSide | None], Record] = field(
        default_factory=lambda: defaultdict(Record)
    )
    by_opponent: dict[uuid.UUID, Record] = field(default_factory=lambda: defaultdict(Record))
    by_opponent_pair: dict[tuple[uuid.UUID, uuid.UUID], Record] = field(
        default_factory=lambda: defaultdict(Record)
    )


def _pair_key(a: uuid.UUID, b: uuid.UUID) -> tuple[uuid.UUID, uuid.UUID]:
    return (a, b) if str(a) < str(b) else (b, a)


def player_breakdown(matches: Iterable[MatchRecord], player_id: uuid.UUID) -> PlayerBreakdown:
    out = PlayerBreakdown()
    for m in matches:
        team = m.team_of(player_id)
        if team is None:
            continue
        me = next(s for s in m.slots if s.player_id == player_id)
        partners = [s for s in m.members(team) if s.player_id != player_id]
        opponents = m.members(_other(team))

        out.overall.add(m, team)
        out.by_side[me.side].add(m, team)
        for p in partners:
            out.by_partner[p.player_id].add(m, team)
            out.by_partner_and_side[(p.player_id, me.side)].add(m, team)
        for o in opponents:
            out.by_opponent[o.player_id].add(m, team)
        if len(opponents) == 2:
            out.by_opponent_pair[_pair_key(opponents[0].player_id, opponents[1].player_id)].add(m, team)
    return out


@dataclass
class PairStats:
    record: Record = field(default_factory=Record)
    # (lewy, prawy); None gdy strona nieznana
    arrangements: dict[tuple[uuid.UUID | None, uuid.UUID | None], Record] = field(
        default_factory=lambda: defaultdict(Record)
    )


def pair_table(matches: Iterable[MatchRecord]) -> dict[tuple[uuid.UUID, uuid.UUID], PairStats]:
    """Bilans każdej pary, która zagrała razem, z podziałem na ustawienie (kto po lewej)."""
    pairs: dict[tuple[uuid.UUID, uuid.UUID], PairStats] = defaultdict(PairStats)
    for m in matches:
        for team in Team:
            members = m.members(team)
            if len(members) != 2:
                continue
            stats = pairs[_pair_key(members[0].player_id, members[1].player_id)]
            stats.record.add(m, team)
            left = next((s.player_id for s in members if s.side is CourtSide.LEFT), None)
            right = next((s.player_id for s in members if s.side is CourtSide.RIGHT), None)
            stats.arrangements[(left, right)].add(m, team)
    return pairs


def player_records(
    matches: Iterable[MatchRecord], include: Callable[[MatchRecord], bool] = lambda _: True
) -> dict[uuid.UUID, Record]:
    """Bilans każdego gracza (ranking, tabela turnieju)."""
    out: dict[uuid.UUID, Record] = defaultdict(Record)
    for m in matches:
        if not include(m):
            continue
        for s in m.slots:
            out[s.player_id].add(m, s.team)
    return out
