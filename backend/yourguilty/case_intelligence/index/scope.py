"""Typed Qdrant scope keys and collection naming (RAG-003).

A scope is the only way the index can address a collection. The public API
never accepts a raw collection name: callers construct a :class:`ScopeKey`
from a case and an access scope, and the index derives the collection name.
Private scopes require a principal; shared scopes reject one. This keeps the
per-scope collection layout and the payload ``scope_key`` in lockstep.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from enum import StrEnum

from pydantic import TypeAdapter, ValidationError

from yourguilty.domain.ids import CaseId, PrincipalId

from .errors import ScopeError

COLLECTION_NAME_LIMIT = 255

_PREFIX_RE = re.compile(r"^[A-Za-z0-9_-]+_$")
_CASE_ID_ADAPTER: TypeAdapter[str] = TypeAdapter(CaseId)
_PRINCIPAL_ID_ADAPTER: TypeAdapter[str] = TypeAdapter(PrincipalId)


def validate_collection_prefix(prefix: str) -> str:
    """Validate a collection prefix such as ``case_`` or a test namespace."""
    if not isinstance(prefix, str) or not _PREFIX_RE.fullmatch(prefix):
        raise ScopeError(
            "collection prefix must contain only letters, digits, '_' or '-' and end with '_'"
        )
    return prefix


def validate_case_id(value: str) -> str:
    """Return a validated case id or raise :class:`ScopeError`."""
    try:
        return _CASE_ID_ADAPTER.validate_python(value)
    except ValidationError as exc:
        raise ScopeError("scope case_id must be a valid CaseId") from exc


def validate_principal_id(value: str) -> str:
    """Return a validated principal id or raise :class:`ScopeError`."""
    try:
        return _PRINCIPAL_ID_ADAPTER.validate_python(value)
    except ValidationError as exc:
        raise ScopeError("principal_id must be a valid PrincipalId") from exc


class ScopeKind(StrEnum):
    """Access scopes that own a dedicated Qdrant collection."""

    RECORD = "record"
    JUDGE_REVIEW = "judge_review"
    PRIVATE = "private"


@dataclass(frozen=True, slots=True)
class ScopeKey:
    """One case-local retrieval scope.

    ``record`` holds admitted and record-facing evidence, ``judge_review`` holds
    submitted items the judge may inspect, and ``private`` holds material for a
    single principal. The payload ``scope_key`` is ``record``,
    ``judge_review`` or ``private:<principal>``.
    """

    case_id: str
    kind: ScopeKind
    principal_id: str | None = None

    def __post_init__(self) -> None:
        kind = self.kind
        if not isinstance(kind, ScopeKind):
            try:
                kind = ScopeKind(kind)
            except ValueError as exc:
                raise ScopeError(f"unknown scope kind: {kind!r}") from exc
            object.__setattr__(self, "kind", kind)

        object.__setattr__(self, "case_id", validate_case_id(self.case_id))

        if kind is ScopeKind.PRIVATE:
            if self.principal_id is None:
                raise ScopeError("private scope requires a principal_id")
            object.__setattr__(
                self,
                "principal_id",
                validate_principal_id(self.principal_id),
            )
        elif self.principal_id is not None:
            raise ScopeError(f"{kind.value} scope must not specify a principal_id")

    @classmethod
    def for_record(cls, case_id: str) -> ScopeKey:
        """Build the record scope for a case."""
        return cls(case_id=case_id, kind=ScopeKind.RECORD)

    @classmethod
    def for_judge_review(cls, case_id: str) -> ScopeKey:
        """Build the judge-review scope for a case."""
        return cls(case_id=case_id, kind=ScopeKind.JUDGE_REVIEW)

    @classmethod
    def for_private(cls, case_id: str, principal_id: str) -> ScopeKey:
        """Build the private scope owned by one principal."""
        return cls(case_id=case_id, kind=ScopeKind.PRIVATE, principal_id=principal_id)

    @property
    def scope_key(self) -> str:
        """Return the payload value that identifies this scope."""
        if self.kind is ScopeKind.PRIVATE:
            return f"private:{self.principal_id}"
        return self.kind.value

    @property
    def collection_suffix(self) -> str:
        """Return the collection-name suffix for this scope."""
        if self.kind is ScopeKind.PRIVATE:
            return f"private__{self.principal_id}"
        return self.kind.value

    def collection_name(self, prefix: str = "case_") -> str:
        """Return the deterministic Qdrant collection name for this scope.

        Qdrant caps collection names at 255 characters. Long valid ids are
        compacted with a SHA-256 suffix rather than truncated ambiguously; the
        full scope is still recorded in collection metadata and payloads.
        """
        validated_prefix = validate_collection_prefix(prefix)
        full_name = f"{validated_prefix}{self.case_id}__{self.collection_suffix}"
        if len(full_name) <= COLLECTION_NAME_LIMIT:
            return full_name
        digest = hashlib.sha256(full_name.encode("utf-8")).hexdigest()[:16]
        keep = COLLECTION_NAME_LIMIT - len(digest) - 2
        return f"{full_name[:keep]}__{digest}"

    def as_metadata(self) -> dict[str, str | None]:
        """Return the JSON-serializable scope record stored with a collection."""
        return {
            "case_id": self.case_id,
            "kind": self.kind.value,
            "principal_id": self.principal_id,
        }


__all__ = [
    "COLLECTION_NAME_LIMIT",
    "ScopeKey",
    "ScopeKind",
    "validate_case_id",
    "validate_collection_prefix",
    "validate_principal_id",
]
