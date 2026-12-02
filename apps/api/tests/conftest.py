import os
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from padel_api.config import Settings, get_settings
from padel_api.db import get_session
from padel_api.main import create_app
from padel_api.models import Base

WEBHOOK_SECRET = "test-secret"
os.environ.setdefault("ANALYSIS_WEBHOOK_SECRET", WEBHOOK_SECRET)


@pytest.fixture
def session_factory() -> sessionmaker[Session]:
    # SQLite w pamięci: szybkie testy bez Postgresa. Modele używają typów przenośnych.
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, expire_on_commit=False)


@pytest.fixture
def client(session_factory: sessionmaker[Session]) -> Iterator[TestClient]:
    app = create_app()

    def _session() -> Iterator[Session]:
        with session_factory() as s:
            yield s

    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_settings] = lambda: Settings(analysis_webhook_secret=WEBHOOK_SECRET)
    with TestClient(app) as c:
        yield c
