from fastapi.testclient import TestClient

from src.api.main import app
from src.shared.exceptions import ProviderAuthFailedError, ProviderError


def test_provider_auth_failed_instantiates_with_502():
    exc = ProviderAuthFailedError("test")
    assert exc.status_code == 502
    assert exc.error_code == "PROVIDER_AUTH_FAILED"


def test_provider_error_does_not_reject_status_code_kwarg():
    # Regression: ProviderError forwarded status_code both positionally-as-kwarg
    # and via **kwargs, causing TypeError "got multiple values for keyword argument".
    exc = ProviderError("test", "boom", status_code=502)
    assert exc.status_code == 502
    assert exc.message == "External service error (test): boom"


def test_provider_error_default_status_follows_retryable():
    assert ProviderError("test", "boom").status_code == 503
    assert ProviderError("test", "boom", retryable=False).status_code == 502


def test_provider_auth_failed_wire_response():
    client = TestClient(app)

    @app.get("/__raise_provider_auth_failed")
    async def _raise():
        raise ProviderAuthFailedError("test")

    try:
        resp = client.get("/__raise_provider_auth_failed")
    finally:
        app.routes.pop()
    assert resp.status_code == 502
    payload = resp.json()
    assert payload["status"] == 502
    assert payload["error_code"] == "PROVIDER_AUTH_FAILED"
