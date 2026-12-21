"""Per-principal scoped memory manager with INV-05 label inheritance (HAR-008).

Stores private notes, workspace items, and summaries partitioned strictly by
``principal_id``. Cross-principal reads are denied uniformly (empty / ``None``)
with zero existence hints. Summary writes inherit the least-permissive
``AccessLabel`` across all source labels via ``AccessLabel.restrict``.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from yourguilty.domain.enums import AccessScopeKind
from yourguilty.domain.ids import PrincipalId, make_id
from yourguilty.domain.models import AccessLabel

MemoryKind = Literal["note", "workspace", "statement", "summary"]


class CrossPrincipalMemoryError(PermissionError):
    """Raised when attempting to write into another principal's memory store."""


class MemoryEntry(BaseModel):
    """Single immutable memory record scoped strictly to one principal."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    memory_id: str
    case_id: str
    principal_id: PrincipalId
    kind: MemoryKind
    content: str = Field(min_length=1, max_length=16_000)
    label: AccessLabel
    source_memory_ids: tuple[str, ...] = ()
    created_at: datetime


class ScopedMemoryManager:
    """In-memory per-principal store enforcing strict isolation and label inheritance."""

    def __init__(self) -> None:
        self._entries: dict[tuple[str, str], dict[str, MemoryEntry]] = {}

    def _bucket(self, case_id: str, principal_id: str) -> dict[str, MemoryEntry]:
        return self._entries.setdefault((case_id, principal_id), {})

    def write(
        self,
        *,
        case_id: str,
        principal_id: PrincipalId,
        kind: MemoryKind,
        content: str,
        source_labels: Sequence[AccessLabel] = (),
        caller_principal_id: PrincipalId | None = None,
        memory_id: str | None = None,
        created_at: datetime | None = None,
    ) -> MemoryEntry:
        """Write an entry owned by *principal_id*, inheriting least-permissive label."""
        if caller_principal_id is not None and caller_principal_id != principal_id:
            raise CrossPrincipalMemoryError(
                "Cross-principal memory writes are forbidden"
            )
        if source_labels:
            label = AccessLabel.restrict(source_labels)
        else:
            label = AccessLabel(
                scope_kind=AccessScopeKind.PRINCIPALS,
                principals=frozenset({principal_id}),
            )

        entry = MemoryEntry(
            memory_id=memory_id or make_id("mem_"),
            case_id=case_id,
            principal_id=principal_id,
            kind=kind,
            content=content,
            label=label,
            created_at=created_at or datetime.now(UTC),
        )
        self._bucket(case_id, principal_id)[entry.memory_id] = entry
        return entry

    def summarize(
        self,
        *,
        case_id: str,
        principal_id: PrincipalId,
        source_memory_ids: Sequence[str],
        summary_text: str,
        extra_labels: Sequence[AccessLabel] = (),
        caller_principal_id: PrincipalId | None = None,
        memory_id: str | None = None,
        created_at: datetime | None = None,
    ) -> MemoryEntry:
        """Write a summary whose label is restricted across all source entries and labels."""
        if caller_principal_id is not None and caller_principal_id != principal_id:
            raise CrossPrincipalMemoryError(
                "Cross-principal memory writes are forbidden"
            )
        bucket = self._bucket(case_id, principal_id)
        collected_labels: list[AccessLabel] = list(extra_labels)
        valid_source_ids: list[str] = []
        for src_id in source_memory_ids:
            if src_id not in bucket:
                raise KeyError(
                    f"Source memory '{src_id}' is not available to principal '{principal_id}'"
                )
            collected_labels.append(bucket[src_id].label)
            valid_source_ids.append(src_id)

        if not collected_labels:
            raise ValueError("summarize requires at least one source memory entry or label")

        inherited_label = AccessLabel.restrict(collected_labels)
        entry = MemoryEntry(
            memory_id=memory_id or make_id("mem_"),
            case_id=case_id,
            principal_id=principal_id,
            kind="summary",
            content=summary_text,
            label=inherited_label,
            source_memory_ids=tuple(valid_source_ids),
            created_at=created_at or datetime.now(UTC),
        )
        bucket[entry.memory_id] = entry
        return entry

    def list_entries(
        self,
        *,
        case_id: str,
        caller_principal_id: str,
        owner_principal_id: str | None = None,
        kind: MemoryKind | None = None,
    ) -> tuple[MemoryEntry, ...]:
        """List caller's own entries; returns ``()`` uniformly on cross-principal queries."""
        target = caller_principal_id if owner_principal_id is None else owner_principal_id
        if caller_principal_id != target:
            return ()
        bucket = self._entries.get((case_id, caller_principal_id), {})
        entries = list(bucket.values())
        if kind is not None:
            entries = [e for e in entries if e.kind == kind]
        entries.sort(key=lambda e: (e.created_at, e.memory_id))
        return tuple(entries)

    def get_entry(
        self,
        *,
        case_id: str,
        caller_principal_id: str,
        memory_id: str,
        owner_principal_id: str | None = None,
    ) -> MemoryEntry | None:
        """Read one entry if owned by caller; returns ``None`` uniformly otherwise."""
        target = caller_principal_id if owner_principal_id is None else owner_principal_id
        if caller_principal_id != target:
            return None
        return self._entries.get((case_id, caller_principal_id), {}).get(memory_id)

    def delete_entry(
        self,
        *,
        case_id: str,
        caller_principal_id: str,
        memory_id: str,
    ) -> bool:
        """Delete one entry belonging to *caller_principal_id*."""
        bucket = self._entries.get((case_id, caller_principal_id), {})
        return bucket.pop(memory_id, None) is not None


__all__ = [
    "CrossPrincipalMemoryError",
    "MemoryEntry",
    "MemoryKind",
    "ScopedMemoryManager",
]
