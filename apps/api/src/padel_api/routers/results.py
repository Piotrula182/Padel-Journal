"""Wyniki meczów i turniejów (americano) oraz statystyki składów.

Cienki router: walidacja (Pydantic), właściciel danych z `CurrentUser`, logika w `padel_api.results`.
"""

import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from padel_api.auth import CurrentUser
from padel_api.db import get_session
from padel_api.models import MatchScoring
from padel_api.results import schemas as s
from padel_api.results import service
from padel_api.results.service import ConflictError, InvalidReferenceError, MatchFilter, NotFoundError

router = APIRouter(tags=["results"])
SessionDep = Annotated[Session, Depends(get_session)]


@contextmanager
def _errors() -> Iterator[None]:
    try:
        yield
    except NotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found") from None
    except ConflictError as e:
        raise HTTPException(status.HTTP_409_CONFLICT, e.detail) from None
    except InvalidReferenceError as e:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, e.detail) from None


def match_filter(
    tournament_id: uuid.UUID | None = None,
    player_id: uuid.UUID | None = None,
    scoring: MatchScoring | None = None,
    date_from: Annotated[datetime | None, Query(description="Od (włącznie).")] = None,
    date_to: Annotated[datetime | None, Query(description="Do (wyłącznie).")] = None,
) -> MatchFilter:
    return MatchFilter(tournament_id, player_id, scoring, date_from, date_to)


FilterDep = Annotated[MatchFilter, Depends(match_filter)]

# --- Gracze ---


@router.get("/players")
def list_players(session: SessionDep, user: CurrentUser) -> list[s.PlayerOut]:
    return [s.PlayerOut.model_validate(p) for p in service.list_players(session, user)]


@router.post("/players", status_code=status.HTTP_201_CREATED)
def create_player(data: s.PlayerIn, session: SessionDep, user: CurrentUser) -> s.PlayerOut:
    with _errors():
        return s.PlayerOut.model_validate(service.create_player(session, user, data))


@router.patch("/players/{player_id}")
def rename_player(
    player_id: uuid.UUID, data: s.PlayerIn, session: SessionDep, user: CurrentUser
) -> s.PlayerOut:
    with _errors():
        return s.PlayerOut.model_validate(service.rename_player(session, user, player_id, data))


@router.delete("/players/{player_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_player(player_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> None:
    with _errors():
        service.delete_player(session, user, player_id)


# --- Turnieje ---


@router.get("/tournaments")
def list_tournaments(session: SessionDep, user: CurrentUser) -> list[s.TournamentOut]:
    return [s.TournamentOut.model_validate(t) for t in service.list_tournaments(session, user)]


@router.post("/tournaments", status_code=status.HTTP_201_CREATED)
def create_tournament(
    data: s.TournamentIn, response: Response, session: SessionDep, user: CurrentUser
) -> s.TournamentOut:
    with _errors():
        t, created = service.create_tournament(session, user, data)
    if not created:
        response.status_code = status.HTTP_200_OK
    return s.TournamentOut.model_validate(t)


@router.get("/tournaments/{tournament_id}")
def get_tournament(tournament_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> s.TournamentDetailOut:
    with _errors():
        return service.tournament_detail(session, user, tournament_id)


@router.delete("/tournaments/{tournament_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_tournament(tournament_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> None:
    with _errors():
        service.delete_tournament(session, user, tournament_id)


# --- Mecze ---


@router.get("/matches")
def list_matches(
    session: SessionDep,
    user: CurrentUser,
    f: FilterDep,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[s.MatchOut]:
    return [service.match_out(m) for m in service.list_matches(session, user, f, limit, offset)]


@router.post("/matches", status_code=status.HTTP_201_CREATED)
def create_match(data: s.MatchIn, response: Response, session: SessionDep, user: CurrentUser) -> s.MatchOut:
    with _errors():
        m, created = service.create_match(session, user, data)
    if not created:
        response.status_code = status.HTTP_200_OK
    return service.match_out(m)


@router.get("/matches/{match_id}")
def get_match(match_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> s.MatchOut:
    with _errors():
        return service.match_out(service.get_match(session, user.id, match_id))


@router.put("/matches/{match_id}")
def replace_match(match_id: uuid.UUID, data: s.MatchIn, session: SessionDep, user: CurrentUser) -> s.MatchOut:
    with _errors():
        return service.match_out(service.replace_match(session, user, match_id, data))


@router.delete("/matches/{match_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_match(match_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> None:
    with _errors():
        service.delete_match(session, user, match_id)


# --- Statystyki ---


@router.get("/stats/player")
def player_stats(
    session: SessionDep,
    user: CurrentUser,
    f: FilterDep,
) -> s.PlayerStatsOut:
    """Bilans gracza (`player_id`, domyślnie Ty) w podziale na stronę, partnera i rywali."""
    with _errors():
        return service.player_stats(session, user, f.player_id, f)


@router.get("/stats/pairs")
def pairs_stats(session: SessionDep, user: CurrentUser, f: FilterDep) -> s.PairsOut:
    """Bilans każdej pary i jej ustawień (kto po lewej, kto po prawej)."""
    return service.pairs_stats(session, user, f)


@router.get("/stats/leaderboard")
def leaderboard(session: SessionDep, user: CurrentUser, f: FilterDep) -> s.LeaderboardOut:
    return service.leaderboard(session, user, f)
