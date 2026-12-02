from padel_api.analysis.port import AnalysisProvider, InvalidWebhookSignatureError, SubmitInput
from padel_api.analysis.providers.mock import MockProvider
from padel_api.analysis.schemas import AnalysisResult, Highlight, ProviderStatus, WebhookEvent
from padel_api.analysis.signature import is_valid_signature, sign_payload


class UnknownProviderError(Exception):
    pass


def get_analysis_provider(name: str, *, webhook_secret: str) -> AnalysisProvider:
    """Fabryka adapterów. Nowy dostawca = nowy plik w ./providers i nowy case tutaj."""
    match name:
        case "mock":
            return MockProvider(webhook_secret)
        case _:
            raise UnknownProviderError(name)


__all__ = [
    "AnalysisProvider",
    "AnalysisResult",
    "Highlight",
    "InvalidWebhookSignatureError",
    "ProviderStatus",
    "SubmitInput",
    "UnknownProviderError",
    "WebhookEvent",
    "get_analysis_provider",
    "is_valid_signature",
    "sign_payload",
]
