"""Model-call audit, cassette references, and retention configuration (DB-013)."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from pathlib import Path

import pytest
from pydantic import ValidationError
from sqlalchemy import select

from tests.support.fixtures import create_test_session
from yourguilty.core.config import AppSettings
from yourguilty.store.models.calls import ModelCallRow, ModelCassetteRow

PACKAGE_ROOT = Path(__file__).resolve().parents[1] / "yourguilty"

# Raw model content is only reachable from admin/eval tooling and the harness
# that records/replays cassettes; the audit models themselves are re-exported
# through store.models.
_ALLOWED_CALL_MODEL_PATHS = (
    "store/models/",
    "api/admin/",
    "evaluation/",
    "harness/",
)
_CALL_MODEL_MARKERS = ("ModelCallRow", "ModelCassetteRow", "store.models.calls")

_SHA = "a" * 64
_SHA_B = "b" * 64
_SHA_C = "c" * 64


def _cassette(**overrides: object) -> ModelCassetteRow:
    values: dict[str, object] = {
        "id": "cass_1",
        "provider": "groq",
        "model": "llama-test",
        "request_hash": _SHA,
        "response_hash": _SHA_B,
        "content_sha256": _SHA_C,
        "storage_uri": "file:///srv/yourguilty/cassettes/cass_1.json",
    }
    values.update(overrides)
    return ModelCassetteRow(**values)  # type: ignore[arg-type]


def test_model_call_columns_never_store_raw_prompt_or_response() -> None:
    """The audit table exposes hashes and metrics only, never raw text columns."""
    columns = set(ModelCallRow.__table__.columns.keys())
    assert columns == {
        "id",
        "principal_id",
        "provider",
        "model",
        "prompt_hash",
        "schema_name",
        "latency_ms",
        "tokens_in",
        "tokens_out",
        "cost_est",
        "raw_ref",
        "created_at",
    }
    assert not any(
        ("prompt" in column and column != "prompt_hash")
        or "response" in column
        or "content" in column
        for column in columns
    )


def test_prompt_hash_validates_and_normalizes_sha256() -> None:
    """Only 64-character SHA-256 hex digests are accepted; case is normalized."""
    row = ModelCallRow(
        id="call_norm",
        principal_id="prin_pros",
        provider="groq",
        model="llama-test",
        prompt_hash=_SHA.upper(),
    )
    assert row.prompt_hash == _SHA

    with pytest.raises(ValueError, match="SHA-256"):
        ModelCallRow(
            id="call_bad",
            provider="groq",
            model="llama-test",
            prompt_hash="abc123",
        )
    with pytest.raises(ValueError, match="SHA-256"):
        ModelCallRow(
            id="call_bad_spaces",
            provider="groq",
            model="llama-test",
            prompt_hash=" " * 64,
        )


def test_call_rows_persist_hashes_and_metrics_without_private_text() -> None:
    """A call row round-trips hashes and metrics while raw_ref stays optional."""
    with create_test_session() as session:
        now = datetime(2026, 12, 14, 12, 0, tzinfo=UTC)
        call = ModelCallRow(
            id="call_1",
            principal_id="prin_pros",
            provider="groq",
            model="llama-test",
            prompt_hash=_SHA,
            schema_name="ProsecutorTurn",
            latency_ms=412,
            tokens_in=1200,
            tokens_out=310,
            cost_est=0.0021,
            created_at=now,
        )
        session.add(call)
        session.flush()

        stored = session.scalars(select(ModelCallRow).where(ModelCallRow.id == "call_1")).one()
        assert stored.prompt_hash == _SHA
        assert stored.raw_ref is None
        assert stored.latency_ms == 412
        assert stored.created_at == now

        with pytest.raises(ValueError):
            ModelCallRow(
                id="call_negative",
                provider="groq",
                model="llama-test",
                prompt_hash=_SHA,
                latency_ms=-1,
            )
        with pytest.raises(ValueError):
            ModelCallRow(
                id="call_negative_cost",
                provider="groq",
                model="llama-test",
                prompt_hash=_SHA,
                cost_est=-0.01,
            )


def test_cassette_reference_round_trip_and_restricted_defaults() -> None:
    """A call references cassette metadata; defaults flag private content."""
    with create_test_session() as session:
        cassette = _cassette()
        session.add(cassette)
        session.flush()
        call = ModelCallRow(
            id="call_with_raw",
            principal_id="prin_def",
            provider="groq",
            model="llama-test",
            prompt_hash=_SHA,
            raw_ref=cassette.id,
        )
        session.add(call)
        session.flush()

        stored_cassette = session.get(ModelCassetteRow, cassette.id)
        assert stored_cassette is not None
        assert stored_cassette.storage_uri.startswith("file:///")
        assert stored_cassette.contains_private_content is True
        assert stored_cassette.retention_class == "standard"
        assert stored_cassette.media_type == "application/json"

        stored_call = session.get(ModelCallRow, call.id)
        assert stored_call is not None
        assert stored_call.raw_ref == cassette.id


def test_cassette_rejects_public_urls_bad_hashes_and_unknown_retention() -> None:
    """Raw cassette content cannot point at public HTTP storage."""
    with pytest.raises(ValueError, match="restricted storage"):
        _cassette(storage_uri="https://example.test/cassettes/cass_1.json")
    with pytest.raises(ValueError, match="SHA-256"):
        _cassette(request_hash="not-a-hash")
    with pytest.raises(ValueError, match="retention_class"):
        _cassette(retention_class="forever")
    with pytest.raises(ValueError, match="size_bytes"):
        _cassette(size_bytes=-1)


def test_deleting_a_cassette_nulls_the_call_reference() -> None:
    """Retention cleanup can delete raw content without deleting the audit row."""
    with create_test_session() as session:
        cassette = _cassette(id="cass_delete_me")
        session.add(cassette)
        session.flush()
        call = ModelCallRow(
            id="call_keep_me",
            provider="groq",
            model="llama-test",
            prompt_hash=_SHA,
            raw_ref=cassette.id,
        )
        session.add(call)
        session.flush()

        session.delete(cassette)
        session.flush()
        session.refresh(call)
        assert call.raw_ref is None
        assert session.get(ModelCassetteRow, "cass_delete_me") is None


def test_retention_settings_defaults_overrides_and_validation() -> None:
    """Retention windows and the cassette directory are server-side settings."""
    settings = AppSettings(
        _env_file=None,
        database_url="postgresql://app:pw@localhost/yg",  # type: ignore[arg-type]
        qdrant_url="http://localhost:6333",
    )
    assert settings.model_call_retention_days == 365
    assert settings.cassette_retention_days == 30
    assert settings.cassette_storage_dir == "./var/cassettes"
    summary = settings.safe_summary()
    assert summary["model_call_retention_days"] == 365
    assert summary["cassette_retention_days"] == 30

    custom = AppSettings(
        _env_file=None,
        database_url="postgresql://app:pw@localhost/yg",  # type: ignore[arg-type]
        qdrant_url="http://localhost:6333",
        model_call_retention_days=7,
        cassette_retention_days=3,
        cassette_storage_dir="D:/restricted/cassettes",
    )
    assert custom.model_call_retention_days == 7
    assert custom.cassette_retention_days == 3

    for overrides in (
        {"model_call_retention_days": 0},
        {"cassette_retention_days": -1},
        {"cassette_storage_dir": ""},
        {"cassette_storage_dir": "https://example.test/cassettes"},
    ):
        with pytest.raises(ValidationError):
            AppSettings(
                _env_file=None,
                database_url="postgresql://app:pw@localhost/yg",  # type: ignore[arg-type]
                qdrant_url="http://localhost:6333",
                **overrides,
            )


def test_call_models_are_confined_to_admin_eval_and_harness() -> None:
    """Only admin, evaluation, harness, and model-definition modules may import them."""
    violations: list[str] = []
    for source_file in PACKAGE_ROOT.rglob("*.py"):
        relative_path = source_file.relative_to(PACKAGE_ROOT).as_posix()
        if any(
            relative_path == allowed.rstrip("/") or relative_path.startswith(allowed)
            for allowed in _ALLOWED_CALL_MODEL_PATHS
        ):
            continue
        contents = source_file.read_text(encoding="utf-8")
        for marker in _CALL_MODEL_MARKERS:
            if re.search(rf"\b{re.escape(marker)}\b", contents):
                violations.append(f"{relative_path}: {marker}")

    assert violations == [], (
        "Model-call/cassette models leaked outside admin/eval/harness: "
        f"{sorted(violations)}"
    )
