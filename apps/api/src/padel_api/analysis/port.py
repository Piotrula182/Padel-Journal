"""Kontrakt z zewnętrzną usługą analizy wideo.

Cały kod konkretnej usługi żyje wyłącznie w ./providers/<nazwa>.py.
Port nie zależy od FastAPI: webhook dostaje surowe bajty i nagłówki.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Protocol

from padel_api.analysis.schemas import AnalysisResult, ProviderStatus, WebhookEvent


@dataclass(frozen=True)
class SubmitInput:
    job_id: str  # nasz analysis_jobs.id, przekazywany usłudze jako referencja
    video_url: str  # presigned GET do oryginału w R2, ważny np. 24 h
    callback_url: str  # {API_URL}/webhooks/analysis/{provider}
    options: Mapping[str, bool] = field(default_factory=dict)


class InvalidWebhookSignatureError(Exception):
    pass


class AnalysisProvider(Protocol):
    name: str
    version: str

    def submit(self, data: SubmitInput) -> str:
        """Wysyła nagranie do analizy, zwraca external_id."""
        ...

    def get_status(self, external_id: str) -> ProviderStatus:
        """Fallback, gdy webhook nie dotrze."""
        ...

    def verify_webhook(self, body: bytes, headers: Mapping[str, str]) -> WebhookEvent:
        """Weryfikuje podpis i zwraca znormalizowane zdarzenie. Zły podpis -> InvalidWebhookSignatureError."""
        ...

    def fetch_result(self, external_id: str) -> AnalysisResult:
        """Pobiera wynik i mapuje go na nasz format."""
        ...
