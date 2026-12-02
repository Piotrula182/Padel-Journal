import uuid

import pytest

from padel_api.models import CourtSide, MatchScoring, Team
from padel_api.results.stats import MatchRecord, Record, Slot, pair_table, player_breakdown, winner

ME, PARTNER, X, Y, Z = (uuid.uuid4() for _ in range(5))
L, R = CourtSide.LEFT, CourtSide.RIGHT


def match(
    a: tuple[uuid.UUID, uuid.UUID],
    b: tuple[uuid.UUID, uuid.UUID],
    *,
    sets: tuple[tuple[int, int], ...] = (),
    points: tuple[int, int] | None = None,
    sides: tuple[CourtSide | None, CourtSide | None] = (None, None),
) -> MatchRecord:
    return MatchRecord(
        id=uuid.uuid4(),
        scoring=MatchScoring.SETS if sets else MatchScoring.POINTS,
        slots=(
            Slot(a[0], Team.A, sides[0]),
            Slot(a[1], Team.A, sides[1]),
            Slot(b[0], Team.B, None),
            Slot(b[1], Team.B, None),
        ),
        sets=sets,
        points=points,
    )


def test_winner_by_sets_points_and_draw() -> None:
    assert winner(MatchScoring.SETS, [(6, 4), (3, 6), (7, 5)], None) is Team.A
    assert winner(MatchScoring.SETS, [(6, 4), (3, 6)], None) is None  # 1:1 w setach = remis
    assert winner(MatchScoring.POINTS, [], (10, 14)) is Team.B
    assert winner(MatchScoring.POINTS, [], (12, 12)) is None


def test_record_counts_and_wilson_interval() -> None:
    r = Record()
    m = match((ME, PARTNER), (X, Y), sets=((6, 4), (6, 2)))
    for _ in range(8):
        r.add(m, Team.A)
    for _ in range(2):
        r.add(m, Team.B)
    d = r.as_dict(min_sample=10)
    assert (d["matches"], d["wins"], d["losses"], d["draws"]) == (10, 8, 2, 0)
    assert d["win_rate"] == pytest.approx(0.8)
    # Wilson 95% dla 8/10: ok. 0.490–0.943
    assert d["win_rate_ci95_low"] == pytest.approx(0.4902, abs=1e-3)
    assert d["win_rate_ci95_high"] == pytest.approx(0.9433, abs=1e-3)
    assert d["low_sample"] is False
    assert (d["games_for"], d["games_against"], d["sets_for"], d["sets_against"]) == (
        8 * 12 + 2 * 6,
        8 * 6 + 2 * 12,
        16 + 0,
        0 + 4,
    )


def test_empty_record_has_no_rate() -> None:
    d = Record().as_dict()
    assert d["win_rate"] is None and d["win_rate_ci95_low"] is None and d["low_sample"] is True


def test_player_breakdown_by_partner_side_and_opponents() -> None:
    matches = [
        match((ME, PARTNER), (X, Y), sets=((6, 3), (6, 4)), sides=(L, R)),  # wygrana, ja po lewej
        match((ME, PARTNER), (X, Z), sets=((2, 6), (3, 6)), sides=(R, L)),  # przegrana, ja po prawej
        match((ME, X), (PARTNER, Y), points=(16, 8)),  # wygrana z X, strona nieznana
        match((PARTNER, X), (Y, Z), points=(10, 14)),  # beze mnie: nie liczy się
    ]
    b = player_breakdown(matches, ME)
    assert (b.overall.matches, b.overall.wins, b.overall.losses) == (3, 2, 1)
    assert (b.by_side[L].wins, b.by_side[L].matches) == (1, 1)
    assert (b.by_side[R].wins, b.by_side[R].matches) == (0, 1)
    assert b.by_side[None].matches == 1
    assert (b.by_partner[PARTNER].matches, b.by_partner[PARTNER].wins) == (2, 1)
    assert (b.by_partner[X].matches, b.by_partner[X].wins) == (1, 1)
    assert b.by_partner_and_side[(PARTNER, L)].wins == 1
    assert b.by_opponent[X].matches == 2  # dwa mecze przeciwko X
    assert b.by_opponent[PARTNER].wins == 1  # raz przeciw partnerowi, wygrana
    assert sum(r.matches for r in b.by_opponent_pair.values()) == 3
    assert b.overall.points_for == 16 and b.overall.points_against == 8


def test_pair_table_with_arrangements() -> None:
    matches = [
        match((ME, PARTNER), (X, Y), sets=((6, 3),), sides=(L, R)),
        match((PARTNER, ME), (X, Y), sets=((6, 3),), sides=(L, R)),  # zamiana stron, wygrana
        match((ME, PARTNER), (X, Y), sets=((3, 6),), sides=(L, R)),
    ]
    table = pair_table(matches)
    key = next(k for k in table if set(k) == {ME, PARTNER})
    pair = table[key]
    assert (pair.record.matches, pair.record.wins) == (3, 2)
    assert (pair.arrangements[(ME, PARTNER)].matches, pair.arrangements[(ME, PARTNER)].wins) == (2, 1)
    assert pair.arrangements[(PARTNER, ME)].wins == 1
    xy = next(k for k in table if set(k) == {X, Y})
    assert table[xy].record.losses == 2 and table[xy].arrangements[(None, None)].matches == 3
