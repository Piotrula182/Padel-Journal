from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Walidowane zmienne środowiskowe (plik .env w apps/api lub zmienne systemowe)."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://postgres@localhost:5432/padel_journal"

    r2_account_id: str = ""
    r2_access_key_id: str = ""
    r2_secret_access_key: str = ""
    r2_bucket: str = "padel-journal-videos"

    analysis_provider: str = "mock"
    analysis_webhook_secret: str  # wymagane, bez domyślnej wartości

    # ZAŁOŻENIE do czasu logowania: wszystkie żądania działają jako ten użytkownik (tylko dev!).
    dev_user_email: str | None = None

    # Adres frontendu (CORS) i publiczny adres API (callbacki webhooków)
    web_url: str = "http://localhost:3000"
    api_url: str = "http://localhost:8000"

    # Tylko lokalnie: wszystkie żądania jako ten użytkownik, dopóki nie ma logowania (padel_api.auth).
    dev_user_email: str | None = None


@lru_cache
def get_settings() -> Settings:
    return Settings()
