import pytest

from padel_api.analysis import (
    InvalidWebhookSignatureError,
    SubmitInput,
    UnknownProviderError,
    get_analysis_provider,
    sign_payload,
)

SECRET = "s3cret"
provider = get_analysis_provider("mock", webhook_secret=SECRET)


def test_returns_highlights_in_our_schema() -> None:
    external_id = provider.submit(
        SubmitInput(job_id="j1", video_url="https://x/v", callback_url="https://x/cb")
    )
    result = provider.fetch_result(external_id)
    assert result.highlights
    assert all(h.end_ms > h.start_ms for h in result.highlights)


def test_accepts_signed_webhook() -> None:
    body = b'{"event_id":"e1","external_id":"m1","status":"completed"}'
    event = provider.verify_webhook(body, {"x-signature": sign_payload(SECRET, body)})
    assert event.event_id == "e1"


def test_rejects_bad_signature() -> None:
    body = b'{"event_id":"e1","external_id":"m1","status":"completed"}'
    with pytest.raises(InvalidWebhookSignatureError):
        provider.verify_webhook(body, {"x-signature": sign_payload("other", body)})


def test_unknown_provider() -> None:
    with pytest.raises(UnknownProviderError):
        get_analysis_provider("nope", webhook_secret=SECRET)
