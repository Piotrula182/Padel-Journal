"""Lokalny podgląd UI bez Postgresa i R2: `uv run python scripts/preview.py`.

Tylko do oglądania strony na własnym komputerze. Baza to plik SQLite w `apps/api/.preview/`
tworzony wprost z modeli (bez migracji). Po zmianie modeli usuń ten katalog.
Dane przykładowe: `uv run python scripts/demo_data.py`.
"""

import os
from pathlib import Path
from typing import Any

import uvicorn
from fastapi import FastAPI, HTTPException
from sqlalchemy import event

from padel_api.config import get_settings
from padel_api.db import get_engine
from padel_api.main import create_app
from padel_api.models import Base
from padel_api.routers.videos import get_storage
from padel_api.storage import MultipartUpload, R2Storage

API_DIR = Path(__file__).resolve().parents[1]
PREVIEW_DIR = API_DIR / ".preview"
DEV_EMAIL = "dev@example.com"


class NoStorage(R2Storage):
    """Podgląd bez R2: listy i notatki działają, wgrywanie i odtwarzanie nie."""

    def __init__(self) -> None:
        self.bucket = "preview"

    def start_multipart_upload(
        self, *, key: str, content_type: str, size_bytes: int, expires_in: int = 6 * 3600
    ) -> MultipartUpload:
        raise HTTPException(status_code=503, detail="storage_not_configured")

    def abort_multipart_upload(self, *, key: str, upload_id: str) -> None:
        pass

    def presign_get(self, key: str, expires_in: int = 3600) -> str:
        return ""

    def delete_object(self, key: str) -> None:
        pass


def configure_env() -> None:
    PREVIEW_DIR.mkdir(exist_ok=True)
    # Nadpisujemy celowo: podgląd nigdy nie ma trafić w prawdziwą bazę z .env.
    os.environ["DATABASE_URL"] = f"sqlite:///{(PREVIEW_DIR / 'preview.db').as_posix()}"
    os.environ["DEV_USER_EMAIL"] = DEV_EMAIL
    os.environ.setdefault("ANALYSIS_WEBHOOK_SECRET", "preview-only-secret")


def create_preview_app() -> FastAPI:
    engine = get_engine()

    @event.listens_for(engine, "connect")
    def _foreign_keys_on(dbapi_conn: Any, _: Any) -> None:  # ON DELETE CASCADE jak w Postgresie
        dbapi_conn.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(engine)
    app = create_app()
    if not get_settings().r2_account_id:
        app.dependency_overrides[get_storage] = NoStorage
    return app


if __name__ == "__main__":
    configure_env()
    uvicorn.run(
        "preview:create_preview_app",
        factory=True,
        app_dir=str(API_DIR / "scripts"),
        reload=True,
        reload_dirs=[str(API_DIR / "src")],
        port=8000,
    )
