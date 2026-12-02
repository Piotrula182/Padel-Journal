from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from padel_api.config import get_settings
from padel_api.routers import results, strava, videos, webhooks


def create_app() -> FastAPI:
    """Fabryka aplikacji: `uvicorn padel_api.main:create_app --factory`."""
    settings = get_settings()
    app = FastAPI(title="Padel Journal API", version="0.1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.web_url],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(videos.router)
    app.include_router(webhooks.router)
    app.include_router(results.router)
    app.include_router(strava.router)

    @app.get("/health", tags=["meta"])
    def health() -> dict[str, str]:
        return {"status": "ok"}

    return app
