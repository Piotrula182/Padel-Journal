"""Parametr `state` w OAuth: podpisany HMAC, wiąże powrót ze Stravy z użytkownikiem (ochrona przed CSRF).

Format: `<user_id>.<expires_epoch>.<nonce>.<hmac>`. Nie potrzebuje tabeli w bazie.
"""

import hashlib
import hmac
import secrets
import time
import uuid

STATE_TTL_S = 600


def _sign(secret: str, payload: str) -> str:
    return hmac.new(secret.encode(), payload.encode(), hashlib.sha256).hexdigest()


def create_state(secret: str, user_id: uuid.UUID, now: float | None = None) -> str:
    expires = int((now if now is not None else time.time()) + STATE_TTL_S)
    payload = f"{user_id}.{expires}.{secrets.token_urlsafe(16)}"
    return f"{payload}.{_sign(secret, payload)}"


def verify_state(secret: str, state: str, user_id: uuid.UUID, now: float | None = None) -> bool:
    payload, _, signature = state.rpartition(".")
    if not payload or not hmac.compare_digest(_sign(secret, payload), signature):
        return False
    parts = payload.split(".")
    if len(parts) != 3 or parts[0] != str(user_id) or not parts[1].isdigit():
        return False
    return int(parts[1]) >= (now if now is not None else time.time())
