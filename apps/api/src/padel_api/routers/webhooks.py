"""Webhooki zewnętrznej usługi analizy.

Zasada: zweryfikuj podpis, zapisz zdarzenie idempotentnie, odpowiedz 200. Cała praca dzieje się w jobie.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from padel_api.analysis import InvalidWebhookSignatureError, UnknownProviderError, get_analysis_provider
from padel_api.config import Settings, get_settings
from padel_api.db import get_session
from padel_api.models import WebhookEvent

router = APIRouter(prefix="/webhooks", tags=["webhooks"])


@router.post("/analysis/{provider_name}")
async def analysis_webhook(
    provider_name: str,
    request: Request,
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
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

    session.add(WebhookEvent(provider=provider.name, event_id=event.event_id, payload=event.model_dump()))
    try:
        session.commit()
    except IntegrityError:
        session.rollback()  # to samo zdarzenie już zapisane: idempotentnie odpowiadamy 200
        return {"ok": True, "duplicate": True}

    # TODO(jobs): zakolejkuj import wyników (provider.fetch_result) w workerze.
    return {"ok": True, "duplicate": False}
