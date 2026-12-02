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

    # Strava (https://www.strava.com/settings/api). Puste = integracja wyłączona.
    strava_client_id: str = ""
    strava_client_secret: str = ""
    # Dowolny losowy ciąg, podawany przy zakładaniu subskrypcji webhooków Stravy
    strava_webhook_verify_token: str = ""
    # id subskrypcji zwrócone przez Stravę; webhooki z innym id odrzucamy
    strava_subscription_id: int | None = None
    # Klucz Fernet do szyfrowania tokenów Stravy w bazie:
    # python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
    strava_token_key: str = ""

    # Tylko lokalnie: bez modułu logowania zalogowany jest ten użytkownik (tworzony przy pierwszym żądaniu)
    dev_user_email: str | None = None

    # Adres frontendu (CORS) i publiczny adres API (callbacki webhooków)
    web_url: str = "http://localhost:3000"
    api_url: str = "http://localhost:8000"


@lru_cache
def get_settings() -> Settings:
    return Settings()
