"""Strava: łączenie konta (OAuth), synchronizacja, dashboard gier padla.

Dane ze Stravy pokazujemy wyłącznie ich właścicielowi (umowa API Stravy).
"""

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import RedirectResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from padel_api.auth import CurrentUser
from padel_api.config import Settings, get_settings
from padel_api.db import get_session
from padel_api.models import StravaActivity
from padel_api.strava import StravaClient, StravaError, StravaRateLimitError, StravaUnauthorizedError, service
from padel_api.strava.crypto import TokenCipher
from padel_api.strava.oauth_state import create_state, verify_state
from padel_api.strava.schemas import (
    Dashboard,
    GameOut,
    GamesPage,
    StravaConnectUrl,
    StravaStatus,
    SyncResult,
)
from padel_api.strava.service import StravaContext

router = APIRouter(prefix="/strava", tags=["strava"])

SessionDep = Annotated[Session, Depends(get_session)]
SettingsDep = Annotated[Settings, Depends(get_settings)]


def get_strava_context(settings: SettingsDep) -> StravaContext:
    if not (settings.strava_client_id and settings.strava_client_secret and settings.strava_token_key):
        raise HTTPException(status_code=503, detail="strava_not_configured")
    return StravaContext(
        client=StravaClient(settings.strava_client_id, settings.strava_client_secret),
        cipher=TokenCipher(settings.strava_token_key),
    )


StravaDep = Annotated[StravaContext, Depends(get_strava_context)]


def _redirect_uri(settings: Settings) -> str:
    return f"{settings.api_url}/strava/callback"


def _web_redirect(settings: Settings, status: str) -> RedirectResponse:
    return RedirectResponse(f"{settings.web_url}/strava?status={status}", status_code=303)


@router.get("/status")
def strava_status(user: CurrentUser, session: SessionDep) -> StravaStatus:
    conn = service.get_connection(session, user.id)
    if conn is None:
        return StravaStatus(connected=False)
    return StravaStatus(connected=True, athlete_name=conn.athlete_name, last_synced_at=conn.last_synced_at)


@router.post("/connect")
def strava_connect(user: CurrentUser, settings: SettingsDep, ctx: StravaDep) -> StravaConnectUrl:
    """Adres strony zgody w Stravie; frontend przekierowuje na niego przeglądarkę."""
    state = create_state(settings.strava_client_secret, user.id)
    return StravaConnectUrl(authorize_url=ctx.client.authorize_url(_redirect_uri(settings), state))


@router.get("/callback", include_in_schema=False)
def strava_callback(
    user: CurrentUser,
    session: SessionDep,
    settings: SettingsDep,
    ctx: StravaDep,
    state: Annotated[str, Query(max_length=300)],
    code: Annotated[str | None, Query(max_length=200)] = None,
    scope: Annotated[str, Query(max_length=300)] = "",
    error: Annotated[str | None, Query(max_length=100)] = None,
) -> RedirectResponse:
    if not verify_state(settings.strava_client_secret, state, user.id):
        raise HTTPException(status_code=400, detail="invalid_state")
    if error or not code:
        return _web_redirect(settings, "denied")
    scopes = set(scope.split(","))
    if not scopes & {"activity:read", "activity:read_all"}:
        return _web_redirect(settings, "missing_scope")  # użytkownik odznaczył dostęp do aktywności
    try:
        token = ctx.client.exchange_code(code)
        service.save_connection(session, ctx, user.id, token, scope)
    except service.AthleteAlreadyConnectedError:
        return _web_redirect(settings, "already_connected")
    except StravaError:
        return _web_redirect(settings, "error")
    return _web_redirect(settings, "connected")


@router.post("/sync")
def strava_sync(user: CurrentUser, session: SessionDep, ctx: StravaDep) -> SyncResult:
    conn = service.get_connection(session, user.id)
    if conn is None:
        raise HTTPException(status_code=404, detail="strava_not_connected")
    if not service.sync_allowed(conn):
        raise HTTPException(status_code=429, detail="sync_cooldown")
    try:
        service.process_pending_events(session, ctx)  # do czasu kolejki jobów
        return service.sync(session, ctx, conn)
    except StravaUnauthorizedError:
        service.remove_connection(session, user.id)
        raise HTTPException(status_code=409, detail="strava_reauth_required") from None
    except StravaRateLimitError:
        raise HTTPException(status_code=503, detail="strava_rate_limited") from None


@router.delete("/connection", status_code=204)
def strava_disconnect(user: CurrentUser, session: SessionDep, ctx: StravaDep) -> None:
    conn = service.get_connection(session, user.id)
    if conn is not None:
        service.disconnect(session, ctx, conn)


@router.get("/dashboard")
def strava_dashboard(
    user: CurrentUser,
    session: SessionDep,
    year: Annotated[int | None, Query(ge=2000, le=2100)] = None,
) -> Dashboard:
    return service.dashboard(session, user.id, year or datetime.now(UTC).year)


@router.get("/games")
def strava_games(
    user: CurrentUser,
    session: SessionDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> GamesPage:
    base = select(StravaActivity).where(StravaActivity.user_id == user.id)
    total = session.scalar(select(func.count()).select_from(base.subquery())) or 0
    rows = session.scalars(base.order_by(StravaActivity.start_date.desc()).limit(limit).offset(offset)).all()
    return GamesPage(items=[GameOut.model_validate(r, from_attributes=True) for r in rows], total=total)
