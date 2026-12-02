"""Webhooki zewnętrznej usługi analizy.

Zasada: zweryfikuj podpis, zapisz zdarzenie idempotentnie, odpowiedz 200. Cała praca dzieje się w jobie.
"""

from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from padel_api.analysis import InvalidWebhookSignatureError, UnknownProviderError, get_analysis_provider
from padel_api.config import Settings, get_settings
from padel_api.db import get_session, get_session_factory
from padel_api.jobs.analysis import handle_webhook_event
from padel_api.models import WebhookEvent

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
