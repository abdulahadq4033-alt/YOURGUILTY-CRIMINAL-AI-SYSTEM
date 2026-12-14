"""Read-only DTOs returned by the principal-scoped repository.

These views intentionally expose only what an authorized caller needs; raw
credential, truth, or storage fields never appear here.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class _View(BaseModel):
    """Immutable DTO base that can be built directly from ORM rows."""

    model_config = ConfigDict(frozen=True, from_attributes=True, extra="ignore")


class EvidenceView(_View):
    """Authorized evidence metadata (no file contents or hidden truth)."""

    id: str
    case_id: str
    kind: str
    title: str
    media_type: str
    owner_principal_id: str
    current_version_id: str | None = None
    created_by: str


class ChunkView(_View):
    """Authorized extracted chunk with locator, provenance, and label."""

    id: str
    evidence_id: str
    document_id: str
    chunk_index: int
    text: str
    locator: dict[str, Any]
    source_kind: str
    extractor: str
    extractor_version: str
    confidence: float | None = None
    extracted_ts: datetime
    supersedes_id: str | None = None
    label: dict[str, Any]


class EventView(_View):
    """Authorized trial event visible through its channel and principal scope."""

    id: str
    trial_id: str
    seq: int
    type: str
    channel: str
    principal_scope: tuple[str, ...]
    payload: dict[str, Any]
    prev_hash: str | None = None
    created_at: datetime
