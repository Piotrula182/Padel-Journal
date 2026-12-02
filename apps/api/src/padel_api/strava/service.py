"""Logika integracji ze Stravą: tokeny, import przyrostowy, zdarzenia webhooków, dashboard.

Wszystko idempotentne: aktywność Stravy ma unikalne `strava_id`, ponowny import ją aktualizuje.
"""

import contextlib
import logging
import uuid
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from pydantic import ValidationError
from sqlalchemy import delete, extract, func, select
from sqlalchemy.orm import Session

from padel_api.models import StravaActivity, StravaConnection, WebhookEvent
from padel_api.strava.client import (
    StravaClient,
    StravaError,
    StravaNotFoundError,
    StravaRateLimitError,
    StravaUnauthorizedError,
)
from padel_api.strava.crypto import TokenCipher
from padel_api.strava.payloads import (
    StravaDetailedActivity,
    StravaSummaryActivity,
    StravaTokenResponse,
    StravaWebhookEvent,
)
from padel_api.strava.schemas import Dashboard, MonthSummary, SyncResult, Totals

logger = logging.getLogger(__name__)

# Typ sportu "Padel" w Stravie (sport_type). Gry zapisane jako inny sport nie są importowane.
PADEL_SPORT_TYPES = frozenset({"Padel"})
WEBHOOK_PROVIDER = "strava"

REFRESH_MARGIN = timedelta(minutes=5)
MAX_LIST_PAGES_PER_SYNC = 10  # 10 x 200 aktywności; reszta przy kolejnej synchronizacji
MAX_DETAIL_REQUESTS_PER_SYNC = 20  # kalorie wymagają osobnego zapytania na grę
SYNC_COOLDOWN = timedelta(minutes=2)


@dataclass(frozen=True)
class StravaContext:
    client: StravaClient
    cipher: TokenCipher


def _utc(dt: datetime) -> datetime:
    # SQLite w testach gubi strefę; w Postgresie to no-op
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def _from_epoch(ts: int) -> datetime:
    return datetime.fromtimestamp(ts, tz=UTC)


# --- połączenie i tokeny -------------------------------------------------------------------------


def get_connection(session: Session, user_id: uuid.UUID) -> StravaConnection | None:
    return session.scalar(select(StravaConnection).where(StravaConnection.user_id == user_id))


def save_connection(
    session: Session, ctx: StravaContext, user_id: uuid.UUID, token: StravaTokenResponse, scope: str
) -> StravaConnection:
    """Zapisuje połączenie po OAuth. Konto Stravy może być połączone tylko z jednym użytkownikiem."""
    if token.athlete is None:
        raise ValueError("token response without athlete")
    taken = session.scalar(
        select(StravaConnection).where(
            StravaConnection.athlete_id == token.athlete.id, StravaConnection.user_id != user_id
        )
    )
    if taken is not None:
        raise AthleteAlreadyConnectedError
    conn = get_connection(session, user_id)
    if conn is not None and conn.athlete_id != token.athlete.id:
        # Inne konto Stravy niż wcześniej: stare gry nie należą do nowego konta
        _delete_user_data(session, user_id)
        conn = None
    if conn is None:
        conn = StravaConnection(user_id=user_id, athlete_id=token.athlete.id)
        session.add(conn)
    conn.athlete_name = token.athlete.display_name
    conn.scope = scope
    _store_tokens(ctx, conn, token)
    session.commit()
    return conn


class AthleteAlreadyConnectedError(Exception):
    pass


def _store_tokens(ctx: StravaContext, conn: StravaConnection, token: StravaTokenResponse) -> None:
    conn.access_token_enc = ctx.cipher.encrypt(token.access_token)
    conn.refresh_token_enc = ctx.cipher.encrypt(token.refresh_token)  # Strava może go zmienić
    conn.expires_at = _from_epoch(token.expires_at)


def access_token(
    session: Session, ctx: StravaContext, conn: StravaConnection, *, force_refresh: bool = False
) -> str:
    """Ważny access token (żyje 6 h); odświeża go z wyprzedzeniem."""
    if force_refresh or _utc(conn.expires_at) - REFRESH_MARGIN <= datetime.now(UTC):
        token = ctx.client.refresh(ctx.cipher.decrypt(conn.refresh_token_enc))
        _store_tokens(ctx, conn, token)
        session.commit()
    return ctx.cipher.decrypt(conn.access_token_enc)


def _delete_user_data(session: Session, user_id: uuid.UUID) -> None:
    session.execute(delete(StravaActivity).where(StravaActivity.user_id == user_id))
    session.execute(delete(StravaConnection).where(StravaConnection.user_id == user_id))


def remove_connection(session: Session, user_id: uuid.UUID) -> None:
    """Usuwa połączenie i wszystkie gry ze Stravy (rozłączenie lub odwołanie dostępu)."""
    _delete_user_data(session, user_id)
    session.commit()


def disconnect(session: Session, ctx: StravaContext, conn: StravaConnection) -> None:
    """Rozłączenie na prośbę użytkownika: odwołujemy dostęp w Stravie i kasujemy dane."""
    # Błąd po stronie Stravy (np. dostęp już odwołany) nie blokuje usunięcia danych u nas
    with contextlib.suppress(StravaError):
        ctx.client.deauthorize(access_token(session, ctx, conn))
    remove_connection(session, conn.user_id)


# --- import --------------------------------------------------------------------------------------


def _upsert(
    session: Session,
    user_id: uuid.UUID,
    act: StravaSummaryActivity,
) -> bool:
    """Zapisuje grę; zwraca True, gdy nowa. Szczegóły (kalorie) tylko z StravaDetailedActivity."""
    row = session.scalar(
        select(StravaActivity).where(StravaActivity.strava_id == act.id, StravaActivity.user_id == user_id)
    )
    created = row is None
    if row is None:
        row = StravaActivity(user_id=user_id, strava_id=act.id, details_fetched=False)
        session.add(row)
    row.name = act.name[:300]
    row.sport_type = act.sport_type
    row.start_date = act.start_date
    # Strava podaje czas lokalny z sufiksem "Z", choć to czas ścienny zawodnika
    row.start_date_local = act.start_date_local.replace(tzinfo=None)
    row.elapsed_time_s = act.elapsed_time
    row.moving_time_s = act.moving_time
    row.average_heartrate = act.average_heartrate
    row.max_heartrate = act.max_heartrate
    if isinstance(act, StravaDetailedActivity):
        row.calories = act.calories
        row.details_fetched = True
    return created


def sync(
    session: Session,
    ctx: StravaContext,
    conn: StravaConnection,
    *,
    max_detail_requests: int = MAX_DETAIL_REQUESTS_PER_SYNC,
) -> SyncResult:
    """Import przyrostowy gier padla (od `synced_until`), potem kalorie dla gier bez szczegółów."""
    result = SyncResult()
    token = access_token(session, ctx, conn)
    # `after` zawsze ustawiony (także 0): wtedy Strava zwraca aktywności od najstarszych
    after = int(_utc(conn.synced_until).timestamp()) if conn.synced_until else 0
    ascending = True
    newest = conn.synced_until
    try:
        for page in range(1, MAX_LIST_PAGES_PER_SYNC + 1):
            activities = ctx.client.list_activities(token, after=after, page=page)
            starts = [a.start_date for a in activities]
            ascending = ascending and starts == sorted(starts)
            for act in activities:
                if newest is None or act.start_date > _utc(newest):
                    newest = act.start_date
                if act.sport_type in PADEL_SPORT_TYPES:
                    if _upsert(session, conn.user_id, act):
                        result.imported += 1
                    else:
                        result.updated += 1
            # Granicę przesuwamy na bieżąco tylko przy kolejności rosnącej; inaczej po pełnej liście,
            # żeby nie pominąć aktywności. Ponowny import tej samej gry tylko ją aktualizuje.
            if ascending or not activities:
                conn.synced_until = newest
            session.commit()
            if not activities:
                break
        _fetch_missing_details(session, ctx, conn, token, max_detail_requests, result)
    except StravaRateLimitError:
        result.rate_limited = True
    result.details_pending = (
        session.scalar(
            select(func.count())
            .select_from(StravaActivity)
            .where(StravaActivity.user_id == conn.user_id, StravaActivity.details_fetched.is_(False))
        )
        or 0
    )
    conn.last_synced_at = datetime.now(UTC)
    session.commit()
    return result


def _fetch_missing_details(
    session: Session,
    ctx: StravaContext,
    conn: StravaConnection,
    token: str,
    limit: int,
    result: SyncResult,
) -> None:
    pending = session.scalars(
        select(StravaActivity)
        .where(StravaActivity.user_id == conn.user_id, StravaActivity.details_fetched.is_(False))
        .order_by(StravaActivity.start_date.desc())
        .limit(limit)
    ).all()
    for row in pending:
        try:
            detail = ctx.client.get_activity(token, row.strava_id)
        except StravaNotFoundError:
            session.delete(row)  # usunięta w Stravie
        else:
            _upsert(session, conn.user_id, detail)
            result.details_fetched += 1
        session.commit()


def sync_allowed(conn: StravaConnection, now: datetime | None = None) -> bool:
    if conn.last_synced_at is None:
        return True
    return (now or datetime.now(UTC)) - _utc(conn.last_synced_at) >= SYNC_COOLDOWN


# --- webhooki ------------------------------------------------------------------------------------


def process_event(session: Session, ctx: StravaContext, event: StravaWebhookEvent) -> None:
    """Przetwarza zdarzenie webhooka. Nie ufamy treści: stan zawsze sprawdzamy w API Stravy.

    Dzięki temu podrobione zdarzenie nie usunie danych (Strava nie podpisuje webhooków).
    """
    conn = session.scalar(select(StravaConnection).where(StravaConnection.athlete_id == event.owner_id))
    if conn is None:
        return
    if event.object_type == "athlete":
        if event.updates.get("authorized") == "false":
            try:
                access_token(session, ctx, conn, force_refresh=True)
            except StravaUnauthorizedError:
                remove_connection(session, conn.user_id)  # dostęp naprawdę odwołany
        return
    try:
        detail = ctx.client.get_activity(access_token(session, ctx, conn), event.object_id)
    except StravaNotFoundError:
        detail = None
    if detail is not None and detail.sport_type in PADEL_SPORT_TYPES:
        _upsert(session, conn.user_id, detail)
    else:  # usunięta, prywatna bez uprawnień albo zmieniona na inny sport
        session.execute(
            delete(StravaActivity).where(
                StravaActivity.strava_id == event.object_id, StravaActivity.user_id == conn.user_id
            )
        )
    session.commit()


def process_pending_events(session: Session, ctx: StravaContext, limit: int = 50) -> int:
    """Job: przetwarza zapisane, nieprzetworzone zdarzenia Stravy. Zwraca liczbę przetworzonych."""
    events = session.scalars(
        select(WebhookEvent)
        .where(WebhookEvent.provider == WEBHOOK_PROVIDER, WebhookEvent.processed_at.is_(None))
        .order_by(WebhookEvent.received_at)
        .limit(limit)
    ).all()
    done = 0
    for stored in events:
        try:
            process_event(session, ctx, StravaWebhookEvent.model_validate(stored.payload))
        except StravaRateLimitError:
            session.rollback()
            break  # spróbujemy w następnym przebiegu
        except StravaUnauthorizedError:
            session.rollback()  # konto bez dostępu; usunie je zdarzenie deautoryzacji lub synchronizacja
        except (StravaError, ValidationError):
            # Jedno złe zdarzenie nie może blokować kolejnych; stan i tak wyrówna synchronizacja
            session.rollback()
            logger.warning("Strava webhook event %s skipped", stored.event_id, exc_info=True)
        stored.processed_at = datetime.now(UTC)
        session.commit()
        done += 1
    return done


# --- dashboard -----------------------------------------------------------------------------------


def _totals(rows: Iterable[StravaActivity]) -> Totals:
    rows = list(rows)
    time_s = sum(r.elapsed_time_s for r in rows)
    calories = [r.calories for r in rows if r.calories is not None]
    hr = [r.average_heartrate for r in rows if r.average_heartrate is not None]
    max_hr = [r.max_heartrate for r in rows if r.max_heartrate is not None]
    return Totals(
        games=len(rows),
        total_time_s=time_s,
        avg_time_s=round(time_s / len(rows)) if rows else None,
        total_calories=round(sum(calories), 1),
        games_with_calories=len(calories),
        avg_heartrate=round(sum(hr) / len(hr), 1) if hr else None,
        max_heartrate=max(max_hr) if max_hr else None,
    )


def dashboard(session: Session, user_id: uuid.UUID, year: int) -> Dashboard:
    """Podsumowanie roku i widok miesięczny (czas lokalny zawodnika)."""
    year_col = extract("year", StravaActivity.start_date_local)
    years = session.scalars(
        select(year_col).where(StravaActivity.user_id == user_id).distinct().order_by(year_col.desc())
    ).all()
    rows = session.scalars(
        select(StravaActivity).where(StravaActivity.user_id == user_id, year_col == year)
    ).all()
    by_month: dict[int, list[StravaActivity]] = {m: [] for m in range(1, 13)}
    for row in rows:
        by_month[row.start_date_local.month].append(row)
    months = [
        MonthSummary(
            month=m,
            games=len(items),
            total_time_s=sum(r.elapsed_time_s for r in items),
            total_calories=round(sum(r.calories or 0 for r in items), 1),
        )
        for m, items in by_month.items()
    ]
    all_games, all_time = session.execute(
        select(func.count(), func.coalesce(func.sum(StravaActivity.elapsed_time_s), 0)).where(
            StravaActivity.user_id == user_id
        )
    ).one()
    return Dashboard(
        year=year,
        available_years=[int(y) for y in years],
        totals=_totals(rows),
        months=months,
        all_time_games=all_games,
        all_time_time_s=int(all_time),
    )
