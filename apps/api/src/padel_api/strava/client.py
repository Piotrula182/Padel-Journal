"""Klient HTTP API Stravy (v3). Jedyne miejsce, które rozmawia ze Stravą.

Limity (aplikacja, wszyscy użytkownicy razem): odczyt 100 zapytań / 15 min i 1000 / dzień
(po podniesieniu limitów 200 / 2000). Przekroczenie = 429, zgłaszamy StravaRateLimitError.
"""

from typing import Any
from urllib.parse import urlencode

import httpx

from padel_api.strava.payloads import StravaDetailedActivity, StravaSummaryActivity, StravaTokenResponse

AUTHORIZE_URL = "https://www.strava.com/oauth/authorize"
TOKEN_URL = "https://www.strava.com/oauth/token"  # noqa: S105 - to adres, nie sekret
DEAUTHORIZE_URL = "https://www.strava.com/oauth/deauthorize"
API_URL = "https://www.strava.com/api/v3"

# activity:read_all, żeby zaimportować też gry oznaczone "Tylko ja"
SCOPE = "read,activity:read_all"
MAX_PER_PAGE = 200


class StravaError(Exception):
    def __init__(self, status_code: int, message: str = "") -> None:
        super().__init__(f"Strava API error {status_code}: {message}")
        self.status_code = status_code


class StravaRateLimitError(StravaError):
    pass


class StravaUnauthorizedError(StravaError):
    """Token odwołany lub nieważny: użytkownik musi połączyć konto ponownie."""


class StravaNotFoundError(StravaError):
    pass


_GRANT_RESOURCES = frozenset({"RefreshToken", "AuthorizationCode"})


def _rejects_grant(response: httpx.Response) -> bool:
    """Strava zwraca np. {"errors": [{"resource": "RefreshToken", "code": "invalid"}]}."""
    try:
        errors = response.json().get("errors", [])
        return any(isinstance(e, dict) and e.get("resource") in _GRANT_RESOURCES for e in errors)
    except (ValueError, AttributeError):
        return False


class StravaClient:
    def __init__(self, client_id: str, client_secret: str, http: httpx.Client | None = None) -> None:
        self._client_id = client_id
        self._client_secret = client_secret
        self._http = http or httpx.Client(timeout=15.0)

    def authorize_url(self, redirect_uri: str, state: str) -> str:
        query = {
            "client_id": self._client_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "approval_prompt": "auto",
            "scope": SCOPE,
            "state": state,
        }
        return f"{AUTHORIZE_URL}?{urlencode(query)}"

    def exchange_code(self, code: str) -> StravaTokenResponse:
        data = self._token_request({"code": code, "grant_type": "authorization_code"})
        return StravaTokenResponse.model_validate(data)

    def refresh(self, refresh_token: str) -> StravaTokenResponse:
        data = self._token_request({"refresh_token": refresh_token, "grant_type": "refresh_token"})
        return StravaTokenResponse.model_validate(data)

    def deauthorize(self, access_token: str) -> None:
        self._check(self._http.post(DEAUTHORIZE_URL, data={"access_token": access_token}))

    def list_activities(
        self, access_token: str, *, after: int | None = None, page: int = 1, per_page: int = MAX_PER_PAGE
    ) -> list[StravaSummaryActivity]:
        params: dict[str, int] = {"page": page, "per_page": min(per_page, MAX_PER_PAGE)}
        if after is not None:
            params["after"] = after
        data = self._get(access_token, "/athlete/activities", params)
        if not isinstance(data, list):
            raise StravaError(502, "expected a list of activities")
        return [StravaSummaryActivity.model_validate(item) for item in data]

    def get_activity(self, access_token: str, activity_id: int) -> StravaDetailedActivity:
        data = self._get(access_token, f"/activities/{activity_id}", {})
        return StravaDetailedActivity.model_validate(data)

    def _token_request(self, extra: dict[str, str]) -> Any:
        body = {"client_id": self._client_id, "client_secret": self._client_secret, **extra}
        response = self._http.post(TOKEN_URL, data=body)
        if response.status_code == 400 and _rejects_grant(response):
            # Odwołany refresh token lub zużyty kod. Inne 400 (np. zły client_secret) to błąd konfiguracji,
            # który nie może skasować danych użytkownika.
            raise StravaUnauthorizedError(400, "grant rejected")
        return self._check(response)

    def _get(self, access_token: str, path: str, params: dict[str, int]) -> Any:
        response = self._http.get(
            f"{API_URL}{path}", params=params, headers={"Authorization": f"Bearer {access_token}"}
        )
        return self._check(response)

    @staticmethod
    def _check(response: httpx.Response) -> Any:
        status = response.status_code
        if status == 429:
            raise StravaRateLimitError(status, "rate limit exceeded")
        if status == 401:
            raise StravaUnauthorizedError(status, "unauthorized")
        if status == 404:
            raise StravaNotFoundError(status, "not found")
        if status >= 400:
            raise StravaError(status, response.text[:200])
        return response.json() if response.content else None
