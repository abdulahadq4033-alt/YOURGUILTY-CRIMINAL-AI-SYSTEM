"""Unit tests for configuration and secrets isolation."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from yourguilty.core.config import (
    AppSettings,
    TruthSettings,
    get_settings,
    get_truth_settings,
)
from yourguilty.core.logging import collect_secret_literals

REPO_ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(autouse=True)
def _clear_settings_caches(monkeypatch: pytest.MonkeyPatch) -> None:
    """Ensure clean environment and reset lru_cache before and after every test."""
    for var in (
        "ENVIRONMENT",
        "LOG_LEVEL",
        "DATABASE_URL",
        "QDRANT_URL",
        "GROQ_API_KEY",
        "XAI_API_KEY",
        "LOCAL_LLM_BASE_URL",
        "HF_TOKEN",
        "API_AUTH_TOKENS",
        "TRUTH_DATABASE_URL",
    ):
        monkeypatch.delenv(var, raising=False)
    get_settings.cache_clear()
    get_truth_settings.cache_clear()
    yield
    get_settings.cache_clear()
    get_truth_settings.cache_clear()


def test_app_settings_fails_fast_when_required_vars_missing() -> None:
    """Missing DATABASE_URL or QDRANT_URL must raise ValidationError."""
    with pytest.raises(ValidationError):
        AppSettings(_env_file=None)  # type: ignore[call-arg]


@pytest.mark.parametrize(
    ("db_url", "qdrant_url"),
    [
        ("", "http://localhost:6333"),
        ("   ", "http://localhost:6333"),
        ("postgresql://app:pw@localhost/yg", ""),
        ("postgresql://app:pw@localhost/yg", "not-a-url"),
    ],
)
def test_app_settings_rejects_blank_or_invalid_required_values(
    db_url: str,
    qdrant_url: str,
) -> None:
    """Blank secrets or invalid URLs must fail fast."""
    with pytest.raises(ValidationError):
        AppSettings(
            _env_file=None,
            database_url=db_url,  # type: ignore[arg-type]
            qdrant_url=qdrant_url,
        )


def test_truth_settings_fails_fast_when_missing_or_blank() -> None:
    """TruthSettings requires non-empty TRUTH_DATABASE_URL."""
    with pytest.raises(ValidationError):
        TruthSettings(_env_file=None)  # type: ignore[call-arg]

    with pytest.raises(ValidationError):
        TruthSettings(_env_file=None, truth_database_url="   ")  # type: ignore[arg-type]


def test_app_settings_never_exposes_truth_database_url(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """AppSettings must ignore TRUTH_DATABASE_URL even if set in the environment."""
    monkeypatch.setenv("DATABASE_URL", "postgresql://app:app_secret@localhost:5432/yourguilty")
    monkeypatch.setenv("QDRANT_URL", "http://localhost:6333")
    monkeypatch.setenv(
        "TRUTH_DATABASE_URL",
        "postgresql://truth_rw:truth_secret@localhost:5432/yourguilty",
    )

    settings = AppSettings(_env_file=None)
    assert not hasattr(settings, "truth_database_url")
    assert "truth_secret" not in str(settings.model_dump())

    truth_settings = TruthSettings(_env_file=None)
    assert "truth_secret" not in repr(truth_settings)
    assert "truth_secret" not in str(truth_settings)
    assert truth_settings.safe_summary() == {"truth_database_url": "***"}


def test_secrets_are_masked_in_repr_str_and_safe_summary(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """API keys and DB credentials must not leak via str(), repr(), or safe_summary()."""
    secret_db = "postgresql://app:super_db_secret@localhost:5432/yourguilty"
    secret_groq = "gsk_super_secret_groq_value"
    secret_xai = "xai_super_secret_value"
    secret_hf = "hf_super_secret_value"

    monkeypatch.setenv("DATABASE_URL", secret_db)
    monkeypatch.setenv("QDRANT_URL", "http://localhost:6333")
    monkeypatch.setenv("GROQ_API_KEY", secret_groq)
    monkeypatch.setenv("XAI_API_KEY", secret_xai)
    monkeypatch.setenv("HF_TOKEN", secret_hf)

    settings = get_settings()
    rendered = f"{settings!r}\n{settings!s}\n{settings.safe_summary()}"
    for secret in (secret_db, secret_groq, secret_xai, secret_hf):
        assert secret not in rendered


def test_blank_optional_env_values_normalize_to_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Empty string placeholders in .env for optional provider keys resolve to None."""
    monkeypatch.setenv("DATABASE_URL", "postgresql://app:pw@localhost:5432/yourguilty")
    monkeypatch.setenv("QDRANT_URL", "http://localhost:6333")
    monkeypatch.setenv("GROQ_API_KEY", "")
    monkeypatch.setenv("XAI_API_KEY", "  ")
    monkeypatch.setenv("LOCAL_LLM_BASE_URL", "")
    monkeypatch.setenv("HF_TOKEN", "")
    monkeypatch.setenv("API_AUTH_TOKENS", "   ")

    settings = AppSettings(_env_file=None)
    assert settings.groq_api_key is None
    assert settings.xai_api_key is None
    assert settings.local_llm_base_url is None
    assert settings.hf_token is None
    assert settings.api_auth_tokens is None
    assert settings.auth_token_map() == {}
    assert settings.safe_summary()["api_auth_tokens_configured"] is False


def test_api_auth_tokens_map_is_parsed_and_redacted(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Configured bearer tokens resolve to user IDs but never render in summaries/logs."""
    token_owner = "owner-token-0123456789abcdef"
    token_other = "other-token-0123456789abcdef"
    raw_map = json.dumps({token_owner: "usr_owner", token_other: "usr_other"})
    monkeypatch.setenv("DATABASE_URL", "postgresql://app:pw@localhost:5432/yourguilty")
    monkeypatch.setenv("QDRANT_URL", "http://localhost:6333")
    monkeypatch.setenv("API_AUTH_TOKENS", raw_map)

    settings = get_settings()
    assert settings.auth_token_map() == {
        token_owner: "usr_owner",
        token_other: "usr_other",
    }
    rendered = f"{settings!r}\n{settings!s}\n{settings.safe_summary()}"
    for secret in (token_owner, token_other, raw_map):
        assert secret not in rendered
    assert settings.safe_summary()["api_auth_tokens_configured"] is True

    literals = collect_secret_literals(settings)
    assert token_owner in literals
    assert token_other in literals
    assert raw_map in literals


@pytest.mark.parametrize(
    "raw_tokens",
    [
        "not-json",
        "[]",
        "{}",
        json.dumps({"short": "usr_owner"}),
        json.dumps({"contains space 0123456789": "usr_owner"}),
        json.dumps({"valid-token-0123456789": ""}),
        json.dumps({"valid-token-0123456789": " usr_owner "}),
        json.dumps({"valid-token-0123456789": 123}),
        json.dumps({"valid-token-0123456789": "x" * 65}),
        json.dumps({"valid-token-0123456789": "usr_owner", "short": "usr_other"}),
        json.dumps({"token\nwith-control": "usr_owner"}),
    ],
)
def test_invalid_api_auth_tokens_fail_fast(raw_tokens: str) -> None:
    """Malformed token maps must be rejected at settings construction."""
    with pytest.raises(ValidationError):
        AppSettings(
            _env_file=None,
            database_url="postgresql://app:pw@localhost:5432/yourguilty",  # type: ignore[arg-type]
            qdrant_url="http://localhost:6333",
            api_auth_tokens=raw_tokens,  # type: ignore[arg-type]
        )


def test_env_example_has_all_expected_keys_and_no_values() -> None:
    """Root .env.example must exist with all documented keys and empty values."""
    env_example = REPO_ROOT / ".env.example"
    assert env_example.exists(), "Expected root .env.example to exist"

    expected_keys = {
        "ENVIRONMENT",
        "LOG_LEVEL",
        "DATABASE_URL",
        "QDRANT_URL",
        "GROQ_API_KEY",
        "XAI_API_KEY",
        "LOCAL_LLM_BASE_URL",
        "HF_TOKEN",
        "API_AUTH_TOKENS",
        "TRUTH_DATABASE_URL",
    }
    found_keys: set[str] = set()
    for raw_line in env_example.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        key, sep, value = line.partition("=")
        assert sep == "=", f"Invalid line in .env.example: {raw_line}"
        assert value == "", f".env.example must not contain values for {key}"
        found_keys.add(key)

    assert expected_keys.issubset(found_keys)
