"""Integracja ze Stravą na danych testowych: fałszywe API Stravy przez httpx.MockTransport."""

import json
import uuid
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from padel_api.auth import get_current_user
from padel_api.config import Settings, get_settings
from padel_api.db import get_session
from padel_api.main import create_app
from padel_api.models import StravaActivity, StravaConnection, User, WebhookEvent
from padel_api.routers.strava import get_strava_context
from padel_api.strava import StravaClient, StravaError, StravaUnauthorizedError, TokenCipher, service
from padel_api.strava.oauth_state import create_state, verify_state
from padel_api.strava.payloads import StravaWebhookEvent
from padel_api.strava.service import StravaContext
from tests.conftest import WEBHOOK_SECRET

CLIENT_SECRET = "strava-secret"
TOKEN_KEY = Fernet.generate_key().decode()
SUBSCRIPTION_ID = 4242
ATHLETE_ID = 777


def _activity(act_id: int, start: str, sport: str = "Padel", **extra: Any) -> dict[str, Any]:
    return {
        "id": act_id,
        "name": f"Gra {act_id}",
        "sport_type": sport,
        "start_date": f"{start}Z",
        "start_date_local": f"{start}Z",
        "elapsed_time": 5400,
        "moving_time": 5000,
        "average_heartrate": 140.0,
        "max_heartrate": 180.0,
        **extra,
    }


@dataclass
class FakeStrava:
    """Minimalne API Stravy: token, lista aktywności (rosnąco po `after`), szczegóły, deauthorize."""

    activities: dict[int, dict[str, Any]] = field(default_factory=dict)
    calories: dict[int, float] = field(default_factory=dict)
    revoked: bool = False
    rate_limit_after: int | None = None  # po tylu zapytaniach do API zwraca 429
    api_calls: int = 0
    refreshes: int = 0
    deauthorized: bool = False

    def handler(self, request: httpx.Request) -> httpx.Response:
        url = request.url
        if url.path == "/oauth/token":
            form = parse_qs(request.content.decode())
            if form["client_secret"] != [CLIENT_SECRET]:
                return httpx.Response(400, json=_bad_request("Application"))
            if self.revoked:
                return httpx.Response(400, json=_bad_request("RefreshToken"))
            if form["grant_type"] == ["refresh_token"]:
                self.refreshes += 1
            body: dict[str, Any] = {
                "access_token": f"access-{self.refreshes}",
                "refresh_token": "refresh-1",
                "expires_at": int((datetime.now(UTC) + timedelta(hours=6)).timestamp()),
            }
            if form["grant_type"] == ["authorization_code"]:
                body["athlete"] = {"id": ATHLETE_ID, "firstname": "Piotr", "lastname": "T"}
            return httpx.Response(200, json=body)
        if url.path == "/oauth/deauthorize":
            self.deauthorized = True
            return httpx.Response(200, json={})
        self.api_calls += 1
        if self.rate_limit_after is not None and self.api_calls > self.rate_limit_after:
            return httpx.Response(429, json={"message": "Rate Limit Exceeded"})
        if url.path == "/api/v3/athlete/activities":
            after = int(url.params.get("after", "0"))
            page, per_page = int(url.params["page"]), int(url.params["per_page"])
            items = sorted(
                (a for a in self.activities.values() if _ts(a["start_date"]) > after),
                key=lambda a: a["start_date"],
            )
            return httpx.Response(200, json=items[(page - 1) * per_page : page * per_page])
        if url.path.startswith("/api/v3/activities/"):
            act_id = int(url.path.rsplit("/", 1)[1])
            if act_id not in self.activities:
                return httpx.Response(404, json={"message": "Record Not Found"})
            return httpx.Response(
                200, json={**self.activities[act_id], "calories": self.calories.get(act_id)}
            )
        return httpx.Response(404)


def _bad_request(resource: str) -> dict[str, Any]:
    return {"message": "Bad Request", "errors": [{"resource": resource, "field": "x", "code": "invalid"}]}


def _ts(iso: str) -> int:
    return int(datetime.fromisoformat(iso).timestamp())


@pytest.fixture
def fake() -> FakeStrava:
    return FakeStrava()


@pytest.fixture
def ctx(fake: FakeStrava) -> StravaContext:
    http = httpx.Client(transport=httpx.MockTransport(fake.handler))
    return StravaContext(client=StravaClient("123", CLIENT_SECRET, http=http), cipher=TokenCipher(TOKEN_KEY))


@pytest.fixture
def user(session_factory: sessionmaker[Session]) -> User:
    with session_factory() as s:
        u = User(email="piotr@example.com")
        s.add(u)
        s.commit()
        return u


@pytest.fixture
def settings() -> Settings:
    return Settings(
        analysis_webhook_secret=WEBHOOK_SECRET,
        strava_client_id="123",
        strava_client_secret=CLIENT_SECRET,
        strava_token_key=TOKEN_KEY,
        strava_webhook_verify_token="verify-me",
        strava_subscription_id=SUBSCRIPTION_ID,
    )


@pytest.fixture
def api(
    session_factory: sessionmaker[Session], user: User, ctx: StravaContext, settings: Settings
) -> Iterator[TestClient]:
    app = create_app()

    def _session() -> Iterator[Session]:
        with session_factory() as s:
            yield s

    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_current_user] = lambda: user
    app.dependency_overrides[get_strava_context] = lambda: ctx
    with TestClient(app) as c:
        yield c


def _connect(api: TestClient, user: User) -> httpx.Response:
    state = create_state(CLIENT_SECRET, user.id)
    return api.get(
        "/strava/callback",
        params={"state": state, "code": "abc", "scope": "read,activity:read_all"},
        follow_redirects=False,
    )


# --- OAuth ---------------------------------------------------------------------------------------


def test_oauth_state_is_bound_to_user_and_expires() -> None:
    uid = uuid.uuid4()
    state = create_state("k", uid, now=1000)
    assert verify_state("k", state, uid, now=1500)
    assert not verify_state("k", state, uid, now=1000 + 601)  # wygasł
    assert not verify_state("k", state, uuid.uuid4(), now=1500)  # inny użytkownik
    assert not verify_state("other", state, uid, now=1500)  # inny klucz
    tampered = state[:-1] + ("1" if state[-1] == "0" else "0")
    assert not verify_state("k", tampered, uid, now=1500)  # zmieniony podpis


def test_connect_returns_authorize_url(api: TestClient) -> None:
    url = api.post("/strava/connect").json()["authorize_url"]
    query = parse_qs(urlparse(url).query)
    assert url.startswith("https://www.strava.com/oauth/authorize?")
    assert query["scope"] == ["read,activity:read_all"]
    assert query["redirect_uri"] == ["http://localhost:8000/strava/callback"]
    assert query["state"]


def test_callback_stores_encrypted_tokens(
    api: TestClient, user: User, session_factory: sessionmaker[Session]
) -> None:
    res = _connect(api, user)
    assert res.status_code == 303
    assert res.headers["location"] == "http://localhost:3000/strava?status=connected"
    with session_factory() as s:
        conn = s.scalars(select(StravaConnection)).one()
        assert conn.athlete_id == ATHLETE_ID and conn.athlete_name == "Piotr T"
        assert "access-" not in conn.access_token_enc  # w bazie tylko szyfrogram
        assert TokenCipher(TOKEN_KEY).decrypt(conn.refresh_token_enc) == "refresh-1"
    assert api.get("/strava/status").json()["connected"] is True


def test_callback_rejects_invalid_state(api: TestClient) -> None:
    res = api.get("/strava/callback", params={"state": "x.y.z.sig", "code": "abc"}, follow_redirects=False)
    assert res.status_code == 400


def test_callback_without_activity_scope(api: TestClient, user: User) -> None:
    state = create_state(CLIENT_SECRET, user.id)
    res = api.get(
        "/strava/callback", params={"state": state, "code": "abc", "scope": "read"}, follow_redirects=False
    )
    assert res.headers["location"].endswith("status=missing_scope")


def test_strava_not_configured(session_factory: sessionmaker[Session], user: User) -> None:
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: Settings(analysis_webhook_secret=WEBHOOK_SECRET)
    app.dependency_overrides[get_current_user] = lambda: user
    with TestClient(app) as c:
        assert c.post("/strava/connect").json()["detail"] == "strava_not_configured"


def test_requires_login(session_factory: sessionmaker[Session]) -> None:
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: Settings(analysis_webhook_secret=WEBHOOK_SECRET)
    with TestClient(app) as c:
        assert c.get("/strava/dashboard").status_code == 401


# --- import --------------------------------------------------------------------------------------


def _connected(session: Session, ctx: StravaContext, user: User) -> StravaConnection:
    token = ctx.client.exchange_code("abc")
    return service.save_connection(session, ctx, user.id, token, "read,activity:read_all")


def test_sync_imports_only_padel_and_is_idempotent(
    fake: FakeStrava, ctx: StravaContext, user: User, session_factory: sessionmaker[Session]
) -> None:
    fake.activities = {
        1: _activity(1, "2026-03-10T18:00:00"),
        2: _activity(2, "2026-03-12T07:00:00", sport="Run"),
        3: _activity(3, "2026-04-01T19:30:00"),
    }
    fake.calories = {1: 650.0, 3: 700.5}
    with session_factory() as s:
        conn = _connected(s, ctx, user)
        first = service.sync(s, ctx, conn)
        assert (first.imported, first.details_fetched, first.details_pending) == (2, 2, 0)
        second = service.sync(s, ctx, conn)  # nic nowego po `synced_until`
        assert (second.imported, second.updated) == (0, 0)
        rows = s.scalars(select(StravaActivity).order_by(StravaActivity.strava_id)).all()
        assert [r.strava_id for r in rows] == [1, 3]
        assert [r.calories for r in rows] == [650.0, 700.5]

        fake.activities[4] = _activity(4, "2026-05-01T10:00:00")
        third = service.sync(s, ctx, conn)
        assert third.imported == 1
        assert s.scalar(select(func.count()).select_from(StravaActivity)) == 3


def test_sync_stops_on_rate_limit_and_resumes(
    fake: FakeStrava, ctx: StravaContext, user: User, session_factory: sessionmaker[Session]
) -> None:
    fake.activities = {i: _activity(i, f"2026-06-{i:02d}T10:00:00") for i in range(1, 6)}
    fake.rate_limit_after = 3  # lista (2 strony) + 1 szczegół
    with session_factory() as s:
        conn = _connected(s, ctx, user)
        result = service.sync(s, ctx, conn)
        assert result.rate_limited and result.imported == 5
        assert (result.details_fetched, result.details_pending) == (1, 4)
        fake.rate_limit_after = None
        resumed = service.sync(s, ctx, conn)
        assert not resumed.rate_limited and resumed.details_pending == 0


def test_expired_token_is_refreshed(
    fake: FakeStrava, ctx: StravaContext, user: User, session_factory: sessionmaker[Session]
) -> None:
    with session_factory() as s:
        conn = _connected(s, ctx, user)
        conn.expires_at = datetime.now(UTC) - timedelta(minutes=1)
        s.commit()
        assert service.access_token(s, ctx, conn) == "access-1"
        assert fake.refreshes == 1


def test_sync_endpoint_and_cooldown(api: TestClient, user: User, fake: FakeStrava) -> None:
    fake.activities = {1: _activity(1, "2026-03-10T18:00:00")}
    _connect(api, user)
    assert api.post("/strava/sync").json()["imported"] == 1
    assert api.post("/strava/sync").json()["detail"] == "sync_cooldown"


def test_sync_with_revoked_access_requires_reconnect(
    api: TestClient, user: User, fake: FakeStrava, session_factory: sessionmaker[Session]
) -> None:
    _connect(api, user)
    with session_factory() as s:
        conn = s.scalars(select(StravaConnection)).one()
        conn.expires_at = datetime.now(UTC)
        s.commit()
    fake.revoked = True
    assert api.post("/strava/sync").json()["detail"] == "strava_reauth_required"
    assert api.get("/strava/status").json()["connected"] is False


# --- dashboard -----------------------------------------------------------------------------------


def test_dashboard_and_games_are_per_user(
    api: TestClient, user: User, fake: FakeStrava, session_factory: sessionmaker[Session]
) -> None:
    fake.activities = {
        1: _activity(1, "2026-03-10T18:00:00", elapsed_time=3600),
        2: _activity(2, "2026-03-20T18:00:00", elapsed_time=5400),
        3: _activity(3, "2026-11-02T23:30:00", elapsed_time=1800),
        4: _activity(4, "2025-12-31T20:00:00"),
    }
    fake.calories = {1: 500.0, 2: 700.0}
    _connect(api, user)
    api.post("/strava/sync")
    with session_factory() as s:  # gra innego użytkownika nie może się pojawić
        other = User(email="ktos@example.com")
        s.add(other)
        s.flush()
        s.add(
            StravaActivity(
                user_id=other.id,
                strava_id=999,
                name="Cudza",
                sport_type="Padel",
                start_date=datetime(2026, 3, 1, tzinfo=UTC),
                start_date_local=datetime(2026, 3, 1),
                elapsed_time_s=100,
                moving_time_s=100,
                details_fetched=True,
            )
        )
        s.commit()

    data = api.get("/strava/dashboard", params={"year": 2026}).json()
    assert data["available_years"] == [2026, 2025]
    totals = data["totals"]
    assert totals["games"] == 3 and totals["total_time_s"] == 10800 and totals["avg_time_s"] == 3600
    assert totals["total_calories"] == 1200.0 and totals["games_with_calories"] == 2
    march, november = data["months"][2], data["months"][10]
    assert (march["games"], march["total_time_s"], march["total_calories"]) == (2, 9000, 1200.0)
    assert november["games"] == 1  # liczy się czas lokalny gry
    assert data["all_time_games"] == 4

    games = api.get("/strava/games", params={"limit": 2}).json()
    assert games["total"] == 4
    assert [g["strava_id"] for g in games["items"]] == [3, 2]


def test_disconnect_deletes_data(
    api: TestClient, user: User, fake: FakeStrava, session_factory: sessionmaker[Session]
) -> None:
    fake.activities = {1: _activity(1, "2026-03-10T18:00:00")}
    _connect(api, user)
    api.post("/strava/sync")
    assert api.delete("/strava/connection").status_code == 204
    assert fake.deauthorized
    with session_factory() as s:
        assert s.scalar(select(func.count()).select_from(StravaActivity)) == 0
        assert s.scalar(select(func.count()).select_from(StravaConnection)) == 0


# --- webhooki ------------------------------------------------------------------------------------


def _event(object_id: int, aspect: str = "create", **extra: Any) -> dict[str, Any]:
    return {
        "object_type": "activity",
        "object_id": object_id,
        "aspect_type": aspect,
        "owner_id": ATHLETE_ID,
        "subscription_id": SUBSCRIPTION_ID,
        "event_time": 1_780_000_000,
        **extra,
    }


def test_webhook_subscription_validation(api: TestClient) -> None:
    params = {"hub.mode": "subscribe", "hub.challenge": "15f7d1a91c1f40f8a748fd134752feb3"}
    ok = api.get("/webhooks/strava", params={**params, "hub.verify_token": "verify-me"})
    assert ok.json() == {"hub.challenge": "15f7d1a91c1f40f8a748fd134752feb3"}
    assert api.get("/webhooks/strava", params={**params, "hub.verify_token": "zly"}).status_code == 403


def test_webhook_is_stored_once(api: TestClient, session_factory: sessionmaker[Session]) -> None:
    first = api.post("/webhooks/strava", json=_event(1))
    second = api.post("/webhooks/strava", json=_event(1))
    assert first.json()["duplicate"] is False and second.json()["duplicate"] is True
    with session_factory() as s:
        stored = s.scalars(select(WebhookEvent)).one()
        assert stored.provider == "strava" and stored.processed_at is None


def test_webhook_rejects_other_subscription(api: TestClient) -> None:
    assert api.post("/webhooks/strava", json=_event(1, subscription_id=1)).status_code == 403
    assert api.post("/webhooks/strava", content=json.dumps({"x": 1})).status_code == 422


def test_pending_events_create_and_delete(
    api: TestClient,
    user: User,
    fake: FakeStrava,
    ctx: StravaContext,
    session_factory: sessionmaker[Session],
) -> None:
    _connect(api, user)
    fake.activities = {5: _activity(5, "2026-07-01T10:00:00"), 6: _activity(6, "2026-07-02T10:00:00", "Ride")}
    fake.calories = {5: 400.0}
    api.post("/webhooks/strava", json=_event(5))
    api.post("/webhooks/strava", json=_event(6))
    with session_factory() as s:
        assert service.process_pending_events(s, ctx) == 2
        rows = s.scalars(select(StravaActivity)).all()
        assert [(r.strava_id, r.calories) for r in rows] == [(5, 400.0)]

    del fake.activities[5]
    api.post("/webhooks/strava", json=_event(5, "delete", event_time=1_780_000_100))
    with session_factory() as s:
        assert service.process_pending_events(s, ctx) == 1
        assert s.scalar(select(func.count()).select_from(StravaActivity)) == 0
        assert service.process_pending_events(s, ctx) == 0  # nic do zrobienia ponownie


def test_forged_delete_event_does_not_remove_game(
    api: TestClient, user: User, fake: FakeStrava, ctx: StravaContext, session_factory: sessionmaker[Session]
) -> None:
    fake.activities = {5: _activity(5, "2026-07-01T10:00:00")}
    _connect(api, user)
    api.post("/strava/sync")
    with session_factory() as s:
        service.process_event(s, ctx, StravaWebhookEvent.model_validate(_event(5, "delete")))
        assert s.scalar(select(func.count()).select_from(StravaActivity)) == 1


def test_deauthorization_event(
    api: TestClient, user: User, fake: FakeStrava, ctx: StravaContext, session_factory: sessionmaker[Session]
) -> None:
    _connect(api, user)
    event = StravaWebhookEvent.model_validate(
        _event(ATHLETE_ID, "update", object_type="athlete", updates={"authorized": "false"})
    )
    with session_factory() as s:
        service.process_event(s, ctx, event)  # podrobione: token nadal działa, nic nie kasujemy
        assert s.scalar(select(func.count()).select_from(StravaConnection)) == 1
        fake.revoked = True
        service.process_event(s, ctx, event)
        assert s.scalar(select(func.count()).select_from(StravaConnection)) == 0


def test_config_error_on_refresh_does_not_delete_data(
    fake: FakeStrava, ctx: StravaContext, user: User, session_factory: sessionmaker[Session]
) -> None:
    bad = StravaContext(
        client=StravaClient("123", "wrong", http=httpx.Client(transport=httpx.MockTransport(fake.handler))),
        cipher=ctx.cipher,
    )
    with session_factory() as s:
        conn = _connected(s, ctx, user)
        conn.expires_at = datetime.now(UTC)
        s.commit()
        with pytest.raises(StravaError) as exc:
            service.access_token(s, bad, conn)
        assert not isinstance(exc.value, StravaUnauthorizedError)


def test_failing_event_does_not_block_others(
    api: TestClient,
    user: User,
    fake: FakeStrava,
    ctx: StravaContext,
    session_factory: sessionmaker[Session],
) -> None:
    _connect(api, user)
    fake.activities = {5: _activity(5, "2026-07-01T10:00:00")}
    with session_factory() as s:  # zdarzenie z niepoprawnym payloadem w bazie
        s.add(WebhookEvent(provider="strava", event_id="broken", payload={"x": 1}))
        s.commit()
    api.post("/webhooks/strava", json=_event(5))
    with session_factory() as s:
        assert service.process_pending_events(s, ctx) == 2
        assert s.scalar(select(func.count()).select_from(StravaActivity)) == 1
