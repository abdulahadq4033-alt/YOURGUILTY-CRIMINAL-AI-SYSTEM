"""Fail-closed MVP bearer-token authentication for protected HTTP routes."""

from __future__ import annotations

import hmac
from collections.abc import Mapping

from fastapi import Request

from yourguilty.api.errors import UnauthorizedAccessError
from yourguilty.core.config import AppSettings


def extract_bearer_token(authorization_header: str | None) -> str | None:
    """Return the bearer token from an Authorization header, or None if malformed."""
    if not authorization_header:
        return None
    parts = authorization_header.split()
    if len(parts) != 2 or parts[0].lower() != "bearer":
        return None
    token = parts[1]
    return token or None


def authenticate_bearer_token(
    authorization_header: str | None,
    token_map: Mapping[str, str],
) -> str | None:
    """Resolve a bearer token to a user id using constant-time comparisons.

    Missing, malformed, unknown, or unconfigured credentials return None; the
    caller renders a uniform unauthorized response (INV-11). Every configured
    token is compared so timing does not depend on map position.
    """
    candidate = extract_bearer_token(authorization_header)
    if candidate is None or not token_map:
        return None
    candidate_bytes = candidate.encode("utf-8")
    matched_user_id: str | None = None
    for configured_token, user_id in token_map.items():
        if hmac.compare_digest(candidate_bytes, configured_token.encode("utf-8")):
            matched_user_id = user_id
    return matched_user_id


def require_authenticated_user(request: Request) -> str:
    """FastAPI dependency returning the authenticated user id or raising uniform 404."""
    settings: AppSettings = request.app.state.settings
    user_id = authenticate_bearer_token(
        request.headers.get("authorization"),
        settings.auth_token_map(),
    )
    if user_id is None:
        raise UnauthorizedAccessError()
    return user_id


__all__ = [
    "authenticate_bearer_token",
    "extract_bearer_token",
    "require_authenticated_user",
]
