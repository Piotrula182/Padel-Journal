import hashlib
import hmac


def sign_payload(secret: str, body: bytes) -> str:
    """HMAC-SHA256 (hex) treści żądania. Wspólny helper dla adapterów, które tak podpisują webhooki."""
    return hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def is_valid_signature(secret: str, body: bytes, signature: str | None) -> bool:
    if not signature:
        return False
    return hmac.compare_digest(sign_payload(secret, body), signature)
