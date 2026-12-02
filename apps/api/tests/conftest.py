import os
from collections.abc import Callable, Iterator
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from padel_api.config import Settings, get_settings
from padel_api.db import get_session, get_session_factory
from padel_api.main import create_app
from padel_api.models import Base
from padel_api.routers.videos import get_storage
from padel_api.storage import CompletedPart, MultipartUpload, R2Storage, StorageError, part_count

WEBHOOK_SECRET = "test-secret"
DEV_EMAIL = "dev@example.com"
os.environ.setdefault("ANALYSIS_WEBHOOK_SECRET", WEBHOOK_SECRET)


class FakeStorage(R2Storage):
    """R2 w pamięci: zapisuje wywołania zamiast łączyć się z Cloudflare."""

    def __init__(self) -> None:
        self.bucket = "test"
        self.objects: dict[str, int] = {}
        self.uploads: dict[str, tuple[str, int]] = {}  # upload_id -> (key, size)
        self.aborted: list[str] = []
        self.deleted: list[str] = []
        self.size_override: int | None = None

    def start_multipart_upload(
        self, *, key: str, content_type: str, size_bytes: int, expires_in: int = 6 * 3600
    ) -> MultipartUpload:
        upload_id = f"up-{len(self.uploads) + 1}"
        self.uploads[upload_id] = (key, size_bytes)
        urls = [f"https://r2.test/{key}?part={n}" for n in range(1, part_count(size_bytes) + 1)]
        return MultipartUpload(upload_id=upload_id, part_urls=urls)

    def complete_multipart_upload(self, *, key: str, upload_id: str, parts: list[CompletedPart]) -> None:
        if upload_id not in self.uploads or any(p.etag == "bad" for p in parts):
            raise StorageError("incomplete")
        _, size = self.uploads.pop(upload_id)
        self.objects[key] = self.size_override if self.size_override is not None else size

    def abort_multipart_upload(self, *, key: str, upload_id: str) -> None:
        self.uploads.pop(upload_id, None)
        self.aborted.append(upload_id)

    def presign_get(self, key: str, expires_in: int = 3600) -> str:
        return f"https://r2.test/{key}?signed=1"

    def object_size(self, key: str) -> int:
        return self.objects[key]

    def delete_object(self, key: str) -> None:
        self.objects.pop(key, None)
        self.deleted.append(key)


@pytest.fixture
def session_factory() -> sessionmaker[Session]:
    # SQLite w pamięci: szybkie testy bez Postgresa. Modele używają typów przenośnych.
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)

    @event.listens_for(engine, "connect")
    def _fk_on(dbapi_conn: Any, _: Any) -> None:  # ON DELETE CASCADE jak w Postgresie
        dbapi_conn.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, expire_on_commit=False)


@pytest.fixture
def storage() -> FakeStorage:
    return FakeStorage()


@pytest.fixture
def app(session_factory: sessionmaker[Session], storage: FakeStorage) -> FastAPI:
    app = create_app()

    def _session() -> Iterator[Session]:
        with session_factory() as s:
            yield s

    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_session_factory] = lambda: session_factory
    app.dependency_overrides[get_storage] = lambda: storage
    app.dependency_overrides[get_settings] = lambda: Settings(
        analysis_webhook_secret=WEBHOOK_SECRET, dev_user_email=DEV_EMAIL
    )
    return app


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app) as c:
        yield c


@pytest.fixture
def login_as(app: FastAPI) -> Callable[[str | None], None]:
    """Przełącza użytkownika (ZAŁOŻENIE: dev-logowanie przez DEV_USER_EMAIL)."""

    def _login(email: str | None) -> None:
        app.dependency_overrides[get_settings] = lambda: Settings(
            analysis_webhook_secret=WEBHOOK_SECRET, dev_user_email=email
        )

    return _login
