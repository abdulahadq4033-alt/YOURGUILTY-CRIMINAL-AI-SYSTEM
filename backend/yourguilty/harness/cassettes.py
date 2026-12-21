"""Deterministic model-call logging and cassette record/replay (HAR-012, DB-013).

- Computes canonical SHA-256 ``request_hash`` over ``(provider, model, messages,
  response_schema, tools, params)``.
- ``mode="record"`` calls the wrapped ``StructuredGenerator``, writes a redacted
  JSON cassette file under restricted local storage, and optionally persists
  identifier/hash-only ``ModelCassetteRow`` + ``ModelCallRow`` records (never raw
  prompt/response text in the DB).
- ``mode="replay"`` returns recorded responses identically without calling any
  provider, raising ``CassetteMissError`` loudly on missing cassettes.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Literal

from sqlalchemy.orm import Session

from yourguilty.domain.enums import RetentionClass
from yourguilty.domain.ids import make_id
from yourguilty.providers.interface import GenerationRequest, GenerationResult, StructuredGenerator
from yourguilty.store.models.calls import ModelCallRow, ModelCassetteRow

CassetteMode = Literal["passthrough", "record", "replay"]

_SECRET_PATTERNS = (
    re.compile(r"gsk_[A-Za-z0-9]{16,}"),
    re.compile(r"sk-[A-Za-z0-9_-]{16,}"),
    re.compile(r"xai-[A-Za-z0-9_-]{16,}"),
    re.compile(r"Bearer\s+[A-Za-z0-9._-]{16,}", re.IGNORECASE),
)


class CassetteMissError(KeyError):
    """Raised loudly in ``replay`` mode when a request has no recorded cassette."""


def redact_secrets(text: str) -> str:
    """Redact common API-key/token patterns before persisting cassette blobs."""
    redacted = text
    for pattern in _SECRET_PATTERNS:
        redacted = pattern.sub("***REDACTED***", redacted)
    return redacted


def compute_request_hash(
    req: GenerationRequest,
    *,
    provider: str = "default",
    model: str = "default",
) -> str:
    """Compute a deterministic 64-char SHA-256 hex digest for *req*."""
    canonical = {
        "provider": provider,
        "model": model,
        "messages": [m.model_dump(mode="json") for m in req.messages],
        "response_schema": req.response_schema,
        "images": [i.model_dump(mode="json") for i in req.images],
        "tools": [t.model_dump(mode="json") for t in req.tools],
        "params": req.params.model_dump(mode="json"),
    }
    encoded = json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class FileCassetteStore:
    """Restricted local JSON cassette storage keyed by ``request_hash``."""

    def __init__(self, root_dir: Path) -> None:
        self._root_dir = root_dir
        self._root_dir.mkdir(parents=True, exist_ok=True)

    def path_for(self, request_hash: str) -> Path:
        return self._root_dir / f"{request_hash}.json"

    def write(
        self,
        *,
        request_hash: str,
        req: GenerationRequest,
        result: GenerationResult,
    ) -> tuple[Path, str, str, int]:
        """Persist redacted request/response JSON; return ``(path, resp_hash, sha256, bytes)``."""
        req_redacted = json.loads(redact_secrets(req.model_dump_json()))
        res_json = redact_secrets(result.model_dump_json())
        res_redacted = json.loads(res_json)
        envelope = {
            "request_hash": request_hash,
            "request": req_redacted,
            "result": res_redacted,
        }
        payload = (json.dumps(envelope, indent=2, sort_keys=True) + "\n").encode("utf-8")
        target = self.path_for(request_hash)
        target.write_bytes(payload)
        resp_hash = _sha256_bytes(res_json.encode("utf-8"))
        content_sha = _sha256_bytes(payload)
        return target, resp_hash, content_sha, len(payload)

    def read(self, request_hash: str) -> GenerationResult:
        """Load recorded ``GenerationResult`` or raise ``CassetteMissError``."""
        target = self.path_for(request_hash)
        if not target.is_file():
            raise CassetteMissError(f"Missing cassette for request_hash={request_hash}")
        data = json.loads(target.read_text(encoding="utf-8"))
        return GenerationResult.model_validate(data["result"])


class CassetteGenerator:
    """Wraps any ``StructuredGenerator`` with record/replay and optional DB audit logging."""

    def __init__(
        self,
        generator: StructuredGenerator | None,
        store: FileCassetteStore,
        *,
        mode: CassetteMode = "record",
        provider_label: str = "default",
        model_label: str = "default",
        db_session: Session | None = None,
        retention_class: RetentionClass = RetentionClass.STANDARD,
    ) -> None:
        if mode != "replay" and generator is None:
            raise ValueError("generator is required unless mode='replay'")
        self._generator = generator
        self._store = store
        self._mode = mode
        self._provider_label = provider_label
        self._model_label = model_label
        self._db = db_session
        self._retention = retention_class

    def _log_db_rows(
        self,
        *,
        req: GenerationRequest,
        result: GenerationResult,
        request_hash: str,
        response_hash: str,
        content_sha256: str,
        storage_uri: str,
        size_bytes: int,
    ) -> None:
        if self._db is None:
            return
        cassette_id = make_id("cas_")
        self._db.add(
            ModelCassetteRow(
                id=cassette_id,
                provider=result.provider,
                model=result.model,
                request_hash=request_hash,
                response_hash=response_hash,
                content_sha256=content_sha256,
                storage_uri=storage_uri,
                size_bytes=size_bytes,
                retention_class=self._retention.value,
                contains_private_content=True,
            )
        )
        self._db.add(
            ModelCallRow(
                id=make_id("mc_"),
                principal_id=req.principal_id,
                provider=result.provider,
                model=result.model,
                prompt_hash=request_hash,
                schema_name=req.call_tag,
                latency_ms=result.latency_ms,
                tokens_in=result.usage.tokens_in,
                tokens_out=result.usage.tokens_out,
                cost_est=result.usage.cost_est_usd,
                raw_ref=cassette_id,
            )
        )
        self._db.commit()

    def generate(self, req: GenerationRequest) -> GenerationResult:
        """Execute, record, or strictly replay *req*."""
        req_hash = compute_request_hash(
            req,
            provider=self._provider_label,
            model=self._model_label,
        )
        if self._mode == "replay":
            return self._store.read(req_hash)

        assert self._generator is not None
        result = self._generator.generate(req)

        if self._mode == "record":
            path, resp_hash, content_sha, size_bytes = self._store.write(
                request_hash=req_hash,
                req=req,
                result=result,
            )
            self._log_db_rows(
                req=req,
                result=result,
                request_hash=req_hash,
                response_hash=resp_hash,
                content_sha256=content_sha,
                storage_uri=str(path),
                size_bytes=size_bytes,
            )
        return result


__all__ = [
    "CassetteGenerator",
    "CassetteMissError",
    "CassetteMode",
    "FileCassetteStore",
    "compute_request_hash",
    "redact_secrets",
]
