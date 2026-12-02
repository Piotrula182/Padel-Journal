"""Webhooki zewnętrznej usługi analizy.

Zasada: zweryfikuj podpis, zapisz zdarzenie idempotentnie, odpowiedz 200. Cała praca dzieje się w jobie.
"""

import hmac
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from padel_api.analysis import InvalidWebhookSignatureError, UnknownProviderError, get_analysis_provider
from padel_api.config import Settings, get_settings
from padel_api.db import get_session, get_session_factory
from padel_api.jobs.analysis import handle_webhook_event
from padel_api.models import WebhookEvent
from padel_api.strava.payloads import StravaWebhookEvent
from padel_api.strava.service import WEBHOOK_PROVIDER as STRAVA_PROVIDER

router = APIRouter(prefix="/webhooks", tags=["webhooks"])


@router.post("/analysis/{provider_name}")
async def analysis_webhook(
    provider_name: str,
    request: Request,
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
    session_factory: Annotated[sessionmaker[Session], Depends(get_session_factory)],
    background: BackgroundTasks,
) -> dict[str, bool]:
    try:
        provider = get_analysis_provider(provider_name, webhook_secret=settings.analysis_webhook_secret)
    except UnknownProviderError:
        raise HTTPException(status_code=404, detail="unknown_provider") from None

    body = await request.body()
    try:
        event = provider.verify_webhook(body, request.headers)
    except InvalidWebhookSignatureError:
        raise HTTPException(status_code=401, detail="invalid_signature") from None
    except ValidationError:
        raise HTTPException(status_code=400, detail="invalid_payload") from None

    stored = WebhookEvent(
        provider=provider.name, event_id=event.event_id, payload=event.model_dump(mode="json")
    )
    session.add(stored)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()  # to samo zdarzenie już zapisane: idempotentnie odpowiadamy 200
        return {"ok": True, "duplicate": True}

    # Praca po odpowiedzi 200. TODO(jobs): przenieść do kolejki na Postgresie.
    background.add_task(handle_webhook_event, session_factory, provider, stored.id)
    return {"ok": True, "duplicate": False}


def _store_event(session: Session, provider: str, event_id: str, payload: dict[str, object]) -> bool:
    """Zapisuje zdarzenie idempotentnie; zwraca False, gdy już było zapisane."""
    session.add(WebhookEvent(provider=provider, event_id=event_id, payload=payload))
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        return False
    return True


@router.get("/strava")
def strava_webhook_verify(
    settings: Annotated[Settings, Depends(get_settings)],
    mode: Annotated[str, Query(alias="hub.mode", max_length=20)],
    challenge: Annotated[str, Query(alias="hub.challenge", max_length=200)],
    verify_token: Annotated[str, Query(alias="hub.verify_token", max_length=200)],
) -> dict[str, str]:
    """Potwierdzenie subskrypcji webhooków Stravy (jednorazowo, przy jej zakładaniu)."""
    expected = settings.strava_webhook_verify_token
    if mode != "subscribe" or not expected or not hmac.compare_digest(verify_token, expected):
        raise HTTPException(status_code=403, detail="invalid_verify_token")
    return {"hub.challenge": challenge}


@router.post("/strava")
def strava_webhook(
    event: StravaWebhookEvent,
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> dict[str, bool]:
    """Strava nie podpisuje webhooków: sprawdzamy id subskrypcji, a job i tak weryfikuje stan w API.

    Strava oczekuje 200 w ciągu 2 sekund, więc tylko zapisujemy zdarzenie.
    """
    if settings.strava_subscription_id is None or event.subscription_id != settings.strava_subscription_id:
        raise HTTPException(status_code=403, detail="unknown_subscription")
    stored = _store_event(session, STRAVA_PROVIDER, event.event_id, event.model_dump())
    # TODO(jobs): zakolejkuj service.process_pending_events; na razie robi to POST /strava/sync
    return {"ok": True, "duplicate": not stored}
