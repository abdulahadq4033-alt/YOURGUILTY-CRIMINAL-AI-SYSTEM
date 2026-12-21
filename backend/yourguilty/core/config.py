"""Server-side application and isolated Truth Engine configuration."""

from __future__ import annotations

import json
import os
from collections.abc import Mapping
from functools import lru_cache
from typing import Literal
from urllib.parse import urlparse

from pydantic import SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_REDACTED = "***"


def _strip_empty_optional(value: object) -> object:
    """Normalize blank env values (e.g. from .env placeholders) to None."""
    if isinstance(value, str) and not value.strip():
        return None
    if isinstance(value, SecretStr) and not value.get_secret_value().strip():
        return None
    return value


def _validate_non_empty_secret(value: SecretStr, field_name: str) -> SecretStr:
    """Reject empty or whitespace-only required secrets."""
    if not value.get_secret_value().strip():
        raise ValueError(f"{field_name} must not be empty")
    return value


def _validate_http_url(value: str, field_name: str) -> str:
    """Ensure a URL string is a valid HTTP or HTTPS URL."""
    cleaned = value.strip()
    parsed = urlparse(cleaned)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError(f"{field_name} must be a valid http/https URL")
    return cleaned


class AppSettings(BaseSettings):
    """Runtime settings for the YOURGUILTY backend (never loads TRUTH_DATABASE_URL)."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    environment: Literal["development", "test", "production"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    database_url: SecretStr
    qdrant_url: str

    # Audit/retention defaults (raw cassettes live only in restricted storage).
    model_call_retention_days: int = 365
    cassette_retention_days: int = 30
    cassette_storage_dir: str = "./var/cassettes"

    # Immutable originals are content-addressed under this server-side root.
    original_storage_dir: str = "./data/originals"

    # Upload validation, parser limits, and rejected-file quarantine (ING-002).
    max_upload_bytes: int = 25 * 1024 * 1024
    max_pdf_pages: int = 500
    parser_timeout_seconds: int = 60
    ocr_min_text_chars: int = 20
    quarantine_storage_dir: str = "./var/quarantine"

    # Structure-aware chunking bounds in characters (ING-006).
    chunk_target_chars: int = 1200
    chunk_max_chars: int = 1800
    chunk_overlap_chars: int = 150

    groq_api_key: SecretStr | None = None
    xai_api_key: SecretStr | None = None
    local_llm_base_url: str | None = None
    hf_token: SecretStr | None = None

    # MVP HTTP bearer-token map: JSON object of opaque token -> user id.
    # Absent/blank means every protected HTTP route denies access (fail closed).
    api_auth_tokens: SecretStr | None = None

    @field_validator("database_url")
    @classmethod
    def _check_database_url(cls, value: SecretStr) -> SecretStr:
        return _validate_non_empty_secret(value, "DATABASE_URL")

    @field_validator("qdrant_url")
    @classmethod
    def _check_qdrant_url(cls, value: str) -> str:
        return _validate_http_url(value, "QDRANT_URL")

    @field_validator("model_call_retention_days", "cassette_retention_days")
    @classmethod
    def _check_retention_days(cls, value: int) -> int:
        if value < 1:
            raise ValueError("Retention day counts must be >= 1")
        return value

    @field_validator("cassette_storage_dir")
    @classmethod
    def _check_cassette_storage_dir(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("CASSETTE_STORAGE_DIR must not be empty")
        if cleaned.lower().startswith(("http://", "https://")):
            raise ValueError("CASSETTE_STORAGE_DIR must be restricted local/object storage")
        return cleaned

    @field_validator("original_storage_dir")
    @classmethod
    def _check_original_storage_dir(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("ORIGINAL_STORAGE_DIR must not be empty")
        if cleaned.lower().startswith(("http://", "https://")):
            raise ValueError("ORIGINAL_STORAGE_DIR must be a local/object path")
        return cleaned

    @field_validator("max_upload_bytes")
    @classmethod
    def _check_max_upload_bytes(cls, value: int) -> int:
        if value < 1:
            raise ValueError("MAX_UPLOAD_BYTES must be >= 1")
        if value > 1024 * 1024 * 1024:
            raise ValueError("MAX_UPLOAD_BYTES must not exceed 1 GiB")
        return value

    @field_validator("max_pdf_pages")
    @classmethod
    def _check_max_pdf_pages(cls, value: int) -> int:
        if not 1 <= value <= 100_000:
            raise ValueError("MAX_PDF_PAGES must be between 1 and 100000")
        return value

    @field_validator("parser_timeout_seconds")
    @classmethod
    def _check_parser_timeout_seconds(cls, value: int) -> int:
        if not 1 <= value <= 3_600:
            raise ValueError("PARSER_TIMEOUT_SECONDS must be between 1 and 3600")
        return value

    @field_validator("ocr_min_text_chars")
    @classmethod
    def _check_ocr_min_text_chars(cls, value: int) -> int:
        if not 1 <= value <= 10_000:
            raise ValueError("OCR_MIN_TEXT_CHARS must be between 1 and 10000")
        return value

    @field_validator("chunk_target_chars", "chunk_max_chars")
    @classmethod
    def _check_chunk_size(cls, value: int) -> int:
        if not 1 <= value <= 100_000:
            raise ValueError("Chunk size settings must be between 1 and 100000")
        return value

    @field_validator("chunk_overlap_chars")
    @classmethod
    def _check_chunk_overlap(cls, value: int) -> int:
        if not 0 <= value <= 100_000:
            raise ValueError("CHUNK_OVERLAP_CHARS must be between 0 and 100000")
        return value

    @model_validator(mode="after")
    def _check_chunk_bounds(self) -> AppSettings:
        if self.chunk_max_chars < self.chunk_target_chars:
            raise ValueError("CHUNK_MAX_CHARS must be >= CHUNK_TARGET_CHARS")
        if self.chunk_overlap_chars >= self.chunk_target_chars:
            raise ValueError("CHUNK_OVERLAP_CHARS must be < CHUNK_TARGET_CHARS")
        return self

    @field_validator("quarantine_storage_dir")
    @classmethod
    def _check_quarantine_storage_dir(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("QUARANTINE_STORAGE_DIR must not be empty")
        if cleaned.lower().startswith(("http://", "https://")):
            raise ValueError("QUARANTINE_STORAGE_DIR must be a local/object path")
        return cleaned

    @field_validator("groq_api_key", "xai_api_key", "hf_token", "api_auth_tokens", mode="before")
    @classmethod
    def _normalize_optional_secret(cls, value: object) -> object:
        return _strip_empty_optional(value)

    @field_validator("api_auth_tokens")
    @classmethod
    def _check_api_auth_tokens(cls, value: SecretStr | None) -> SecretStr | None:
        if value is None:
            return None
        try:
            payload = json.loads(value.get_secret_value())
        except json.JSONDecodeError as exc:
            raise ValueError(
                "API_AUTH_TOKENS must be a JSON object mapping tokens to user IDs"
            ) from exc
        if not isinstance(payload, dict) or not payload:
            raise ValueError("API_AUTH_TOKENS must be a non-empty JSON object")
        for token, user_id in payload.items():
            if (
                not isinstance(token, str)
                or len(token) < 16
                or any(
                    character.isspace() or not character.isprintable()
                    for character in token
                )
            ):
                raise ValueError(
                    "API_AUTH_TOKENS keys must be tokens of at least 16 "
                    "non-whitespace printable characters"
                )
            if (
                not isinstance(user_id, str)
                or not user_id
                or user_id.strip() != user_id
                or len(user_id) > 64
            ):
                raise ValueError(
                    "API_AUTH_TOKENS values must be user IDs of 1..64 characters"
                )
        return value

    def auth_token_map(self) -> dict[str, str]:
        """Return the validated bearer-token -> user-id map without logging it."""
        if self.api_auth_tokens is None:
            return {}
        payload = json.loads(self.api_auth_tokens.get_secret_value())
        return {str(token): str(user_id) for token, user_id in payload.items()}

    @field_validator("local_llm_base_url", mode="before")
    @classmethod
    def _normalize_optional_url(cls, value: object) -> object:
        return _strip_empty_optional(value)

    @field_validator("local_llm_base_url")
    @classmethod
    def _check_local_llm_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _validate_http_url(value, "LOCAL_LLM_BASE_URL")

    def safe_summary(self) -> dict[str, object]:
        """Return a log-safe summary with all secrets redacted."""
        return {
            "environment": self.environment,
            "log_level": self.log_level,
            "database_url": _REDACTED,
            "qdrant_url": self.qdrant_url,
            "groq_api_key_configured": self.groq_api_key is not None,
            "xai_api_key_configured": self.xai_api_key is not None,
            "local_llm_base_url": self.local_llm_base_url,
            "hf_token_configured": self.hf_token is not None,
            "api_auth_tokens_configured": self.api_auth_tokens is not None,
            "model_call_retention_days": self.model_call_retention_days,
            "cassette_retention_days": self.cassette_retention_days,
            "max_upload_bytes": self.max_upload_bytes,
            "max_pdf_pages": self.max_pdf_pages,
            "parser_timeout_seconds": self.parser_timeout_seconds,
            "ocr_min_text_chars": self.ocr_min_text_chars,
            "chunk_target_chars": self.chunk_target_chars,
            "chunk_max_chars": self.chunk_max_chars,
            "chunk_overlap_chars": self.chunk_overlap_chars,
        }


Settings = AppSettings


class TruthSettings(BaseSettings):
    """Isolated settings for the Truth Engine and evaluation harness only."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    truth_database_url: SecretStr

    @field_validator("truth_database_url")
    @classmethod
    def _check_truth_database_url(cls, value: SecretStr) -> SecretStr:
        return _validate_non_empty_secret(value, "TRUTH_DATABASE_URL")

    def safe_summary(self) -> dict[str, object]:
        """Return a log-safe summary without exposing the truth DB credential."""
        return {"truth_database_url": _REDACTED}


@lru_cache(maxsize=1)
def get_settings() -> AppSettings:
    """Return cached application settings loaded from environment."""
    return AppSettings()  # type: ignore[call-arg]


@lru_cache(maxsize=1)
def get_truth_settings() -> TruthSettings:
    """Return cached Truth Engine settings (must not be called by agent runtime)."""
    return TruthSettings()  # type: ignore[call-arg]


_FORBIDDEN_AGENT_ENV_KEYS = ("TRUTH_DATABASE_URL",)


def assert_no_truth_env(env: Mapping[str, str] | None = None) -> None:
    """Raise if any Hidden Truth credential variable is present in an agent environment.

    Safe to call from agent/orchestration startup code without importing ``yourguilty.truth``.
    Never reads or includes secret values in error messages.
    """
    source = os.environ if env is None else env
    lowered = {key.upper() for key in source}
    found = sorted(key for key in _FORBIDDEN_AGENT_ENV_KEYS if key in lowered)
    if found:
        names = ", ".join(found)
        raise RuntimeError(
            f"Hidden Truth credential environment variable(s) forbidden in agent process: {names}"
        )
