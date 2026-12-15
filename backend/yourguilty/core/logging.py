"""Structured JSON logging with secret/private-field redaction and correlation context."""

from __future__ import annotations

import json
import logging
import os
import re
import time
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import UTC, datetime
from typing import Any

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

from yourguilty.core.config import AppSettings

REDACTED_VALUE = "[REDACTED]"
CORRELATION_HEADER = "X-Correlation-ID"

correlation_id_var: ContextVar[str | None] = ContextVar("correlation_id", default=None)
trial_id_var: ContextVar[str | None] = ContextVar("trial_id", default=None)
principal_id_var: ContextVar[str | None] = ContextVar("principal_id", default=None)

_SENSITIVE_KEY_SUBSTRINGS = (
    "api_key",
    "apikey",
    "secret",
    "password",
    "passwd",
    "token",
    "authorization",
    "database_url",
    "truth_database_url",
    "dsn",
    "private_prompt",
    "private_text",
    "hidden_truth",
)

_SECRET_TEXT_PATTERNS = (
    re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._\-~+/]+=*"),
    re.compile(r"\b(?:gsk_|xai-|hf_)[A-Za-z0-9_\-]{8,}\b"),
    re.compile(r"(?i)(postgres(?:ql)?(?:\+\w+)?://[^:\s/]+:)([^@\s]+)(@)"),
)

_STANDARD_LOG_ATTRS = frozenset(logging.LogRecord("", 0, "", 0, "", (), None).__dict__.keys())


def _is_sensitive_key(key: str) -> bool:
    """Return True when a field key indicates a secret or private field."""
    lowered = key.lower()
    return any(part in lowered for part in _SENSITIVE_KEY_SUBSTRINGS)


def _redact_string(text: str, secret_literals: tuple[str, ...]) -> str:
    """Scrub known secret literals and credential patterns from a string."""
    cleaned = text
    for literal in secret_literals:
        if literal and literal in cleaned:
            cleaned = cleaned.replace(literal, REDACTED_VALUE)
    for idx, pattern in enumerate(_SECRET_TEXT_PATTERNS):
        if idx == 0:
            cleaned = pattern.sub(rf"\1{REDACTED_VALUE}", cleaned)
        elif idx == 2:
            cleaned = pattern.sub(rf"\1{REDACTED_VALUE}\3", cleaned)
        else:
            cleaned = pattern.sub(REDACTED_VALUE, cleaned)
    return cleaned


def _sanitize_value(value: Any, secret_literals: tuple[str, ...]) -> Any:
    """Recursively sanitize nested dicts, lists, tuples, and strings."""
    if isinstance(value, str):
        return _redact_string(value, secret_literals)
    if isinstance(value, dict):
        sanitized: dict[str, Any] = {}
        for k, v in value.items():
            key_str = str(k)
            if _is_sensitive_key(key_str):
                sanitized[key_str] = REDACTED_VALUE
            else:
                sanitized[key_str] = _sanitize_value(v, secret_literals)
        return sanitized
    if isinstance(value, (list, tuple)):
        return [_sanitize_value(item, secret_literals) for item in value]
    return value


def collect_secret_literals(settings: AppSettings | None = None) -> tuple[str, ...]:
    """Gather configured non-empty secret strings to guarantee exact-match redaction."""
    literals: list[str] = []
    if settings is not None:
        for secret in (
            settings.database_url,
            settings.groq_api_key,
            settings.xai_api_key,
            settings.hf_token,
            settings.api_auth_tokens,
        ):
            if secret is not None:
                val = secret.get_secret_value().strip()
                if val:
                    literals.append(val)
        for bearer_token in settings.auth_token_map():
            literals.append(bearer_token)
    truth_url = os.environ.get("TRUTH_DATABASE_URL", "").strip()
    if truth_url:
        literals.append(truth_url)
    return tuple(dict.fromkeys(literals))


class RedactingFilter(logging.Filter):
    """Logging filter that redacts secrets and private fields before formatting."""

    def __init__(self, secret_literals: tuple[str, ...] = ()) -> None:
        super().__init__()
        self.secret_literals = secret_literals

    def filter(self, record: logging.LogRecord) -> bool:
        """Scrub record message, args, and extra attributes in place."""
        rendered_message = record.getMessage()
        record.msg = _redact_string(rendered_message, self.secret_literals)
        record.args = ()

        for key in list(record.__dict__.keys()):
            if key in _STANDARD_LOG_ATTRS:
                continue
            if _is_sensitive_key(key):
                record.__dict__[key] = REDACTED_VALUE
            else:
                record.__dict__[key] = _sanitize_value(
                    record.__dict__[key],
                    self.secret_literals,
                )

        if getattr(record, "correlation_id", None) is None:
            record.correlation_id = correlation_id_var.get()
        if getattr(record, "trial_id", None) is None:
            record.trial_id = trial_id_var.get()
        if getattr(record, "principal_id", None) is None:
            record.principal_id = principal_id_var.get()
        return True


class JsonLogFormatter(logging.Formatter):
    """Single-line JSON log formatter including correlation identifiers."""

    def format(self, record: logging.LogRecord) -> str:
        """Render a LogRecord as a JSON object string."""
        payload: dict[str, Any] = {
            "ts": datetime.fromtimestamp(record.created, tz=UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "correlation_id": getattr(record, "correlation_id", None),
            "trial_id": getattr(record, "trial_id", None),
            "principal_id": getattr(record, "principal_id", None),
        }

        extra_fields: dict[str, Any] = {}
        for key, value in record.__dict__.items():
            if key in _STANDARD_LOG_ATTRS or key in payload:
                continue
            extra_fields[key] = value
        if extra_fields:
            payload["extra"] = extra_fields

        if record.exc_info:
            payload["exc_type"] = record.exc_info[0].__name__ if record.exc_info[0] else "Exception"

        return json.dumps(payload, default=str, ensure_ascii=False)


def configure_logging(
    level: str = "INFO",
    settings: AppSettings | None = None,
    *,
    logger_name: str = "yourguilty",
) -> logging.Logger:
    """Configure structured JSON logging with redaction for the application logger."""
    logger = logging.getLogger(logger_name)
    logger.setLevel(getattr(logging, level.upper(), logging.INFO))
    logger.propagate = False

    handler = logging.StreamHandler()
    handler.setFormatter(JsonLogFormatter())
    handler.addFilter(RedactingFilter(collect_secret_literals(settings)))

    logger.handlers.clear()
    logger.addHandler(handler)
    return logger


@contextmanager
def bind_log_context(
    *,
    correlation_id: str | None = None,
    trial_id: str | None = None,
    principal_id: str | None = None,
) -> Iterator[None]:
    """Temporarily bind correlation, trial, and principal IDs for structured logs."""
    tokens = []
    if correlation_id is not None:
        tokens.append((correlation_id_var, correlation_id_var.set(correlation_id)))
    if trial_id is not None:
        tokens.append((trial_id_var, trial_id_var.set(trial_id)))
    if principal_id is not None:
        tokens.append((principal_id_var, principal_id_var.set(principal_id)))
    try:
        yield
    finally:
        for var, token in reversed(tokens):
            var.reset(token)


class CorrelationMiddleware(BaseHTTPMiddleware):
    """Attach correlation/trial/principal context and emit structured request logs."""

    def __init__(self, app: Any, *, logger_name: str = "yourguilty.http") -> None:
        super().__init__(app)
        self._logger = logging.getLogger(logger_name)

    async def dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        incoming_cid = request.headers.get(CORRELATION_HEADER, "").strip()
        correlation_id = incoming_cid[:64] if incoming_cid else uuid.uuid4().hex
        trial_id = request.path_params.get("trial_id") or request.headers.get("X-Trial-ID")
        principal_id = request.headers.get("X-Principal-ID")

        start = time.perf_counter()
        with bind_log_context(
            correlation_id=correlation_id,
            trial_id=trial_id,
            principal_id=principal_id,
        ):
            response = await call_next(request)
            latency_ms = round((time.perf_counter() - start) * 1000, 2)
            resolved_trial_id = trial_id or request.path_params.get("trial_id")
            response.headers[CORRELATION_HEADER] = correlation_id
            log_extra = {
                "method": request.method,
                "path": str(request.url.path),
                "status_code": response.status_code,
                "latency_ms": latency_ms,
            }
            if resolved_trial_id and resolved_trial_id != trial_id:
                token = trial_id_var.set(str(resolved_trial_id))
                try:
                    self._logger.info("http_request", extra=log_extra)
                finally:
                    trial_id_var.reset(token)
            else:
                self._logger.info("http_request", extra=log_extra)
            return response
