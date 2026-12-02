from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from padel_api.analysis import sign_payload
from padel_api.models import WebhookEvent
from tests.conftest import WEBHOOK_SECRET

BODY = b'{"event_id":"evt_1","external_id":"mock_1","status":"completed"}'


def _post(client: TestClient, body: bytes, signature: str, provider: str = "mock"):  # type: ignore[no-untyped-def]
    return client.post(f"/webhooks/analysis/{provider}", content=body, headers={"x-signature": signature})


def test_health(client: TestClient) -> None:
    assert client.get("/health").json() == {"status": "ok"}


def test_valid_webhook_is_stored_once(client: TestClient, session_factory: sessionmaker[Session]) -> None:
    sig = sign_payload(WEBHOOK_SECRET, BODY)
    first = _post(client, BODY, sig)
    second = _post(client, BODY, sig)
    assert first.status_code == 200 and first.json()["duplicate"] is False
    assert second.status_code == 200 and second.json()["duplicate"] is True
    with session_factory() as s:
        assert s.scalar(select(func.count()).select_from(WebhookEvent)) == 1


def test_bad_signature_is_rejected(client: TestClient) -> None:
    assert _post(client, BODY, "deadbeef").status_code == 401


def test_invalid_payload_is_rejected(client: TestClient) -> None:
    body = b'{"nope":true}'
    assert _post(client, body, sign_payload(WEBHOOK_SECRET, body)).status_code == 400


def test_unknown_provider_is_404(client: TestClient) -> None:
    assert _post(client, BODY, "x", provider="acme").status_code == 404
