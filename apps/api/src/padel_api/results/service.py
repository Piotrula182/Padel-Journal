"""Logika wyników: zapis meczów/turniejów i budowa statystyk.

Każde zapytanie filtruje po `user_id` właściciela danych (reguła 6).
"""

import uuid
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import datetime

from sqlalchemy import Select, exists, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from padel_api.models import Match, MatchPlayer, MatchScoring, Player, Tournament, User
from padel_api.results import schemas as s
from padel_api.results import stats

DEFAULT_SELF_NAME = "Ja"


class NotFoundError(Exception):
    pass


class ConflictError(Exception):
    def __init__(self, detail: str) -> None:
        super().__init__(detail)
        self.detail = detail


def _commit_or_conflict(session: Session, detail: str) -> None:
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise ConflictError(detail) from None


class InvalidReferenceError(Exception):
    def __init__(self, detail: str) -> None:
        super().__init__(detail)
        self.detail = detail


# --- Gracze ---


def _self_player(session: Session, user_id: uuid.UUID) -> Player | None:
    return session.scalar(select(Player).where(Player.user_id == user_id, Player.is_self))


def ensure_self_player(session: Session, user: User) -> Player:
    player = _self_player(session, user.id)
    if player is not None:
        return player
    base = (user.name or DEFAULT_SELF_NAME).strip()[:90] or DEFAULT_SELF_NAME
    name, n = base, 1
    while _name_taken(session, user.id, name):
        n += 1
        name = f"{base} ({n})"
    session.add(Player(user_id=user.id, name=name, is_self=True))
    try:
        session.commit()
    except IntegrityError:
        session.rollback()  # równoległe żądanie utworzyło go pierwsze
    player = _self_player(session, user.id)
    if player is None:
        raise ConflictError("self_player_conflict")
    return player


def _name_taken(session: Session, user_id: uuid.UUID, name: str, exclude: uuid.UUID | None = None) -> bool:
    q = select(Player.id).where(Player.user_id == user_id, Player.name == name)
    if exclude is not None:
        q = q.where(Player.id != exclude)
    return session.scalar(q) is not None


def list_players(session: Session, user: User) -> Sequence[Player]:
    ensure_self_player(session, user)
    return session.scalars(
        select(Player).where(Player.user_id == user.id).order_by(Player.is_self.desc(), Player.name)
    ).all()


def get_player(session: Session, user_id: uuid.UUID, player_id: uuid.UUID) -> Player:
    player = session.scalar(select(Player).where(Player.user_id == user_id, Player.id == player_id))
    if player is None:
        raise NotFoundError
    return player


def create_player(session: Session, user: User, data: s.PlayerIn) -> Player:
    if _name_taken(session, user.id, data.name):
        raise ConflictError("player_name_taken")
    player = Player(user_id=user.id, name=data.name)
    session.add(player)
    _commit_or_conflict(session, "player_name_taken")
    return player


def rename_player(session: Session, user: User, player_id: uuid.UUID, data: s.PlayerIn) -> Player:
    player = get_player(session, user.id, player_id)
    if _name_taken(session, user.id, data.name, exclude=player.id):
        raise ConflictError("player_name_taken")
    player.name = data.name
    _commit_or_conflict(session, "player_name_taken")
    return player


def delete_player(session: Session, user: User, player_id: uuid.UUID) -> None:
    player = get_player(session, user.id, player_id)
    if player.is_self:
        raise ConflictError("cannot_delete_self")
    if session.scalar(select(exists().where(MatchPlayer.player_id == player.id))):
        raise ConflictError("player_has_matches")
    session.delete(player)
    session.commit()


# --- Turnieje ---


def _existing[T: (Match, Tournament)](
    session: Session, model: type[T], obj_id: uuid.UUID, user_id: uuid.UUID
) -> T | None:
    """Rekord o ID podanym przez klienta (idempotentny POST). Cudze ID = konflikt, bez ujawniania danych."""
    obj = session.get(model, obj_id)
    if obj is not None and obj.user_id != user_id:
        raise ConflictError("id_taken")
    return obj


def list_tournaments(session: Session, user: User) -> Sequence[Tournament]:
    return session.scalars(
        select(Tournament).where(Tournament.user_id == user.id).order_by(Tournament.played_at.desc())
    ).all()


def get_tournament(session: Session, user_id: uuid.UUID, tournament_id: uuid.UUID) -> Tournament:
    t = session.scalar(
        select(Tournament).where(Tournament.user_id == user_id, Tournament.id == tournament_id)
    )
    if t is None:
        raise NotFoundError
    return t


def create_tournament(session: Session, user: User, data: s.TournamentIn) -> tuple[Tournament, bool]:
    """Zwraca (turniej, czy_utworzony). Powtórzony POST z tym samym `id` zwraca istniejący."""
    if data.id is not None and (existing := _existing(session, Tournament, data.id, user.id)):
        return existing, False
    fields = data.model_dump(exclude={"id"})
    t = Tournament(user_id=user.id, **fields)
    if data.id is not None:
        t.id = data.id
    session.add(t)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()  # równoległy POST z tym samym id zapisał go pierwszy
        if data.id is not None and (existing := _existing(session, Tournament, data.id, user.id)):
            return existing, False
        raise
    return t, True


def delete_tournament(session: Session, user: User, tournament_id: uuid.UUID) -> None:
    t = get_tournament(session, user.id, tournament_id)
    # Jawnie, nie tylko przez ON DELETE CASCADE: działa też bez wymuszania FK (SQLite w testach).
    for m in session.scalars(_match_query(user.id, MatchFilter(tournament_id=t.id))):
        session.delete(m)
    session.flush()  # najpierw mecze (ORM nie zna relacji mecz–turniej, więc sam kolejności nie ustali)
    session.delete(t)
    session.commit()


# --- Mecze ---


def match_out(m: Match) -> s.MatchOut:
    sets = [s.SetScore(a=x["a"], b=x["b"]) for x in m.sets] if m.sets else None
    points = (m.points_a, m.points_b) if m.points_a is not None and m.points_b is not None else None
    return s.MatchOut(
        id=m.id,
        tournament_id=m.tournament_id,
        played_at=m.played_at,
        scoring=m.scoring,
        sets=sets,
        points_a=m.points_a,
        points_b=m.points_b,
        round_no=m.round_no,
        location=m.location,
        notes=m.notes,
        players=[
            s.MatchPlayerOut(player_id=p.player_id, team=p.team, side=p.side)
            for p in sorted(m.players, key=lambda p: (p.team, p.side or "", str(p.player_id)))
        ],
        winner=stats.winner(m.scoring, ((x["a"], x["b"]) for x in m.sets or []), points),
    )


def _check_refs(session: Session, user_id: uuid.UUID, data: s.MatchIn) -> None:
    ids = {p.player_id for p in data.players}
    found = set(session.scalars(select(Player.id).where(Player.user_id == user_id, Player.id.in_(ids))))
    if found != ids:
        raise InvalidReferenceError("unknown_player")
    if data.tournament_id is not None:
        try:
            get_tournament(session, user_id, data.tournament_id)
        except NotFoundError:
            raise InvalidReferenceError("unknown_tournament") from None


def _apply(m: Match, data: s.MatchIn) -> None:
    m.tournament_id = data.tournament_id
    m.played_at = data.played_at
    m.scoring = data.scoring
    m.sets = [x.model_dump() for x in data.sets] if data.sets else None
    m.points_a = data.points_a
    m.points_b = data.points_b
    m.round_no = data.round_no
    m.location = data.location
    m.notes = data.notes
    m.players = [MatchPlayer(player_id=p.player_id, team=p.team, side=p.side) for p in data.players]


def get_match(session: Session, user_id: uuid.UUID, match_id: uuid.UUID) -> Match:
    m = session.scalar(select(Match).where(Match.user_id == user_id, Match.id == match_id))
    if m is None:
        raise NotFoundError
    return m


def create_match(session: Session, user: User, data: s.MatchIn) -> tuple[Match, bool]:
    """Zwraca (mecz, czy_utworzony). Powtórzony POST z tym samym `id` zwraca istniejący."""
    if data.id is not None and (existing := _existing(session, Match, data.id, user.id)):
        return existing, False
    _check_refs(session, user.id, data)
    m = Match(user_id=user.id)
    if data.id is not None:
        m.id = data.id
    _apply(m, data)
    session.add(m)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()  # równoległy POST z tym samym id zapisał go pierwszy
        if data.id is not None and (existing := _existing(session, Match, data.id, user.id)):
            return existing, False
        raise
    return m, True


def replace_match(session: Session, user: User, match_id: uuid.UUID, data: s.MatchIn) -> Match:
    m = get_match(session, user.id, match_id)
    _check_refs(session, user.id, data)
    m.players.clear()
    session.flush()  # najpierw usuń stare składy (unikalne match_id + team + side)
    _apply(m, data)
    session.commit()
    return m


def delete_match(session: Session, user: User, match_id: uuid.UUID) -> None:
    session.delete(get_match(session, user.id, match_id))
    session.commit()


@dataclass(frozen=True)
class MatchFilter:
    tournament_id: uuid.UUID | None = None
    player_id: uuid.UUID | None = None
    scoring: MatchScoring | None = None
    date_from: datetime | None = None
    date_to: datetime | None = None


def _match_query(user_id: uuid.UUID, f: MatchFilter) -> Select[Match]:
    q = select(Match).where(Match.user_id == user_id)
    if f.tournament_id is not None:
        q = q.where(Match.tournament_id == f.tournament_id)
    if f.player_id is not None:
        q = q.where(Match.players.any(MatchPlayer.player_id == f.player_id))
    if f.scoring is not None:
        q = q.where(Match.scoring == f.scoring)
    if f.date_from is not None:
        q = q.where(Match.played_at >= f.date_from)
    if f.date_to is not None:
        q = q.where(Match.played_at < f.date_to)
    return q


def list_matches(
    session: Session, user: User, f: MatchFilter, limit: int = 100, offset: int = 0
) -> Sequence[Match]:
    q = _match_query(user.id, f).order_by(Match.played_at.desc(), Match.id).limit(limit).offset(offset)
    return session.scalars(q).all()


# --- Statystyki ---


def _to_record(m: Match) -> stats.MatchRecord:
    points = (m.points_a, m.points_b) if m.points_a is not None and m.points_b is not None else None
    return stats.MatchRecord(
        id=m.id,
        scoring=m.scoring,
        slots=tuple(stats.Slot(p.player_id, p.team, p.side) for p in m.players),
        sets=tuple((x["a"], x["b"]) for x in m.sets or []),
        points=points,
        tournament_id=m.tournament_id,
    )


def _records(session: Session, user: User, f: MatchFilter) -> list[stats.MatchRecord]:
    return [_to_record(m) for m in session.scalars(_match_query(user.id, f)).all()]


def _names(session: Session, user_id: uuid.UUID) -> dict[uuid.UUID, str]:
    rows = session.execute(select(Player.id, Player.name).where(Player.user_id == user_id)).all()
    return {pid: name for pid, name in rows}


def _ref(names: dict[uuid.UUID, str], player_id: uuid.UUID) -> s.PlayerRefOut:
    return s.PlayerRefOut(player_id=player_id, name=names.get(player_id, "?"))


def _rec(r: stats.Record) -> s.RecordOut:
    return s.RecordOut.model_validate(r.as_dict(stats.MIN_SAMPLE))


def player_stats(
    session: Session, user: User, player_id: uuid.UUID | None, f: MatchFilter
) -> s.PlayerStatsOut:
    player = get_player(session, user.id, player_id) if player_id else ensure_self_player(session, user)
    names = _names(session, user.id)
    b = stats.player_breakdown(_records(session, user, replace(f, player_id=player.id)), player.id)
    return s.PlayerStatsOut(
        player=_ref(names, player.id),
        min_sample=stats.MIN_SAMPLE,
        overall=_rec(b.overall),
        by_side=[s.SideOut(side=k, record=_rec(r)) for k, r in stats.sorted_groups(b.by_side)],
        by_partner=[
            s.PartnerOut(partner=_ref(names, k), record=_rec(r)) for k, r in stats.sorted_groups(b.by_partner)
        ],
        by_partner_and_side=[
            s.PartnerSideOut(partner=_ref(names, k[0]), side=k[1], record=_rec(r))
            for k, r in stats.sorted_groups(b.by_partner_and_side)
        ],
        by_opponent=[
            s.OpponentOut(opponent=_ref(names, k), record=_rec(r))
            for k, r in stats.sorted_groups(b.by_opponent)
        ],
        by_opponent_pair=[
            s.OpponentPairOut(opponents=[_ref(names, k[0]), _ref(names, k[1])], record=_rec(r))
            for k, r in stats.sorted_groups(b.by_opponent_pair)
        ],
    )


def pairs_stats(session: Session, user: User, f: MatchFilter) -> s.PairsOut:
    names = _names(session, user.id)
    table = stats.pair_table(_records(session, user, f))
    ordered = sorted(table.items(), key=lambda kv: (-kv[1].record.matches, -(kv[1].record.win_rate or 0.0)))
    return s.PairsOut(
        min_sample=stats.MIN_SAMPLE,
        pairs=[
            s.PairOut(
                players=[_ref(names, k[0]), _ref(names, k[1])],
                record=_rec(p.record),
                arrangements=[
                    s.PairArrangementOut(
                        left=_ref(names, lr[0]) if lr[0] else None,
                        right=_ref(names, lr[1]) if lr[1] else None,
                        record=_rec(r),
                    )
                    for lr, r in stats.sorted_groups(p.arrangements)
                ],
            )
            for k, p in ordered
        ],
    )


def leaderboard(session: Session, user: User, f: MatchFilter) -> s.LeaderboardOut:
    names = _names(session, user.id)
    recs = stats.player_records(_records(session, user, f))
    return s.LeaderboardOut(
        min_sample=stats.MIN_SAMPLE,
        rows=[
            s.LeaderboardRowOut(player=_ref(names, k), record=_rec(r)) for k, r in stats.sorted_groups(recs)
        ],
    )


def tournament_detail(session: Session, user: User, tournament_id: uuid.UUID) -> s.TournamentDetailOut:
    t = get_tournament(session, user.id, tournament_id)
    matches = session.scalars(
        _match_query(user.id, MatchFilter(tournament_id=t.id)).order_by(
            Match.round_no.nulls_last(), Match.played_at, Match.id
        )
    ).all()
    names = _names(session, user.id)
    recs = stats.player_records(_to_record(m) for m in matches)

    def rank(item: tuple[uuid.UUID, stats.Record]) -> tuple[int, int, int, int, str]:
        pid, r = item
        # Americano: suma punktów, potem bilans punktów; mecze na sety: wygrane, potem bilans gemów.
        return (
            -r.points_for,
            -(r.points_for - r.points_against),
            -r.wins,
            -(r.games_for - r.games_against),
            names.get(pid, ""),
        )

    return s.TournamentDetailOut(
        tournament=s.TournamentOut.model_validate(t),
        matches=[match_out(m) for m in matches],
        standings=[
            s.StandingOut(player=_ref(names, pid), record=_rec(r))
            for pid, r in sorted(recs.items(), key=rank)
        ],
    )
