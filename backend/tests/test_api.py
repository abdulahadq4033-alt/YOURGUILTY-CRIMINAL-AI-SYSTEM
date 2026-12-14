"""API skeleton tests: /health, versioned router, RFC 7807 errors, uniform 404."""

from __future__ import annotations

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from pydantic import ValidationError

from yourguilty.api.app import create_app
from yourguilty.api.errors import (
    PROBLEM_JSON_MEDIA_TYPE,
    ResourceNotFoundError,
    UnauthorizedAccessError,
)
from yourguilty.core.config import AppSettings, get_settings


def _make_settings() -> AppSettings:
    """Build deterministic test AppSettings without touching real env files."""
    return AppSettings(
        _env_file=None,
        environment="test",
        database_url="postgresql://app:testpw@localhost:5432/yourguilty",  # type: ignore[arg-type]
        qdrant_url="http://localhost:6333",
    )


@pytest.fixture()
def client() -> TestClient:
    """Return a TestClient wired to a test FastAPI app."""
    app = create_app(settings=_make_settings())

    @app.get("/_test/missing-domain")
    async def _raise_missing() -> None:
        raise ResourceNotFoundError()

    @app.get("/_test/unauthorized-domain")
    async def _raise_unauthorized() -> None:
        raise UnauthorizedAccessError()

    @app.get("/_test/http-403")
    async def _raise_http_403() -> None:
        raise HTTPException(status_code=403, detail="Secret case exists but forbidden")

    @app.get("/_test/http-404")
    async def _raise_http_404() -> None:
        raise HTTPException(status_code=404, detail="Case does not exist")

    @app.get("/_test/items/{item_id}")
    async def _typed_param(item_id: int) -> dict[str, int]:
        return {"item_id": item_id}

    @app.get("/_test/boom")
    async def _raise_boom() -> None:
        raise RuntimeError("secret_internal_db_error")

    return TestClient(app, raise_server_exceptions=False)


def test_create_app_fails_fast_when_required_settings_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Calling create_app() without env settings must fail fast."""
    for var in ("DATABASE_URL", "QDRANT_URL"):
        monkeypatch.delenv(var, raising=False)
    get_settings.cache_clear()
    with pytest.raises(ValidationError):
        create_app()


@pytest.mark.parametrize("path", ["/health", "/api/v1/health"])
def test_health_endpoints_return_200(client: TestClient, path: str) -> None:
    """Both root /health and versioned /api/v1/health return 200 OK."""
    response = client.get(path)
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "environment": "test"}


def test_unknown_route_returns_rfc7807_problem_json(client: TestClient) -> None:
    """Missing route returns 404 application/problem+json with RFC 7807 fields."""
    response = client.get("/api/v1/nonexistent")
    assert response.status_code == 404
    assert response.headers["content-type"].startswith(PROBLEM_JSON_MEDIA_TYPE)
    body = response.json()
    assert body == {
        "type": "about:blank",
        "title": "Not Found",
        "status": 404,
        "detail": "Resource not found.",
        "instance": "/api/v1/nonexistent",
    }


def test_missing_and_unauthorized_domain_errors_share_identical_shape(
    client: TestClient,
) -> None:
    """ResourceNotFoundError and UnauthorizedAccessError produce identical 404 shape."""
    missing = client.get("/_test/missing-domain")
    unauthorized = client.get("/_test/unauthorized-domain")

    assert missing.status_code == 404
    assert unauthorized.status_code == 404
    assert missing.headers["content-type"].startswith(PROBLEM_JSON_MEDIA_TYPE)
    assert unauthorized.headers["content-type"].startswith(PROBLEM_JSON_MEDIA_TYPE)

    missing_body = missing.json()
    unauthorized_body = unauthorized.json()
    assert missing_body.keys() == unauthorized_body.keys()
    assert {k: v for k, v in missing_body.items() if k != "instance"} == {
        k: v for k, v in unauthorized_body.items() if k != "instance"
    }


def test_http_403_and_404_share_identical_problem_shape_without_leaking_detail(
    client: TestClient,
) -> None:
    """HTTP 403 and 404 must not reveal whether a resource existed."""
    resp_403 = client.get("/_test/http-403")
    resp_404 = client.get("/_test/http-404")

    assert resp_403.status_code == 404
    assert resp_404.status_code == 404
    assert "Secret case exists" not in resp_403.text
    assert {k: v for k, v in resp_403.json().items() if k != "instance"} == {
        k: v for k, v in resp_404.json().items() if k != "instance"
    }


def test_validation_error_and_internal_error_return_problem_json(client: TestClient) -> None:
    """422 validation errors and 500 internal errors follow RFC 7807 without leaks."""
    val_resp = client.get("/_test/items/not-an-int")
    assert val_resp.status_code == 422
    assert val_resp.headers["content-type"].startswith(PROBLEM_JSON_MEDIA_TYPE)
    val_body = val_resp.json()
    assert val_body["status"] == 422
    assert val_body["title"] == "Unprocessable Entity"
    assert "errors" in val_body

    err_resp = client.get("/_test/boom")
    assert err_resp.status_code == 500
    assert err_resp.headers["content-type"].startswith(PROBLEM_JSON_MEDIA_TYPE)
    assert "secret_internal_db_error" not in err_resp.text
    assert err_resp.json()["title"] == "Internal Server Error"
