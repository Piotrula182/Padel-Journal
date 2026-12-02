"""Adapter na czas developmentu: niczego nie wysyła, zwraca przykładowe highlighty.

Webhook symulujesz ręcznie: POST z nagłówkiem x-signature = HMAC-SHA256(secret, body).
"""

import uuid
from collections.abc import Mapping

from padel_api.analysis.port import InvalidWebhookSignatureError, SubmitInput
from padel_api.analysis.schemas import AnalysisResult, ProviderStatus, WebhookEvent
from padel_api.analysis.signature import is_valid_signature


class MockProvider:
    name = "mock"
    version = "1"

    def __init__(self, webhook_secret: str) -> None:
        self._secret = webhook_secret

    def submit(self, data: SubmitInput) -> str:
        return f"mock_{uuid.uuid4()}"

    def get_status(self, external_id: str) -> ProviderStatus:
        return ProviderStatus.COMPLETED

    def verify_webhook(self, body: bytes, headers: Mapping[str, str]) -> WebhookEvent:
        if not is_valid_signature(self._secret, body, headers.get("x-signature")):
            raise InvalidWebhookSignatureError
        return WebhookEvent.model_validate_json(body)

    def fetch_result(self, external_id: str) -> AnalysisResult:
        return AnalysisResult.model_validate(
            {
                "highlights": [
                    {"start_ms": 61_000, "end_ms": 75_500, "type": "rally", "score": 0.82},
                    {"start_ms": 312_000, "end_ms": 319_000, "type": "smash", "score": 0.91},
                    {"start_ms": 1_204_000, "end_ms": 1_212_000, "type": "winner", "score": 0.77},
                ],
                "stats": {"schema_version": 1, "data": {"rallies": 84, "longest_rally_shots": 23}},
                "raw": {"external_id": external_id, "source": "mock"},
            }
        )
