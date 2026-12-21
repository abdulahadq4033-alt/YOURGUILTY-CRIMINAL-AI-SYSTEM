"""Scoped Qdrant indexing and audited disclosure copies (RAG-003).

Public surface:

- :class:`ScopeKey` -- the only way to address a collection.
- :class:`QdrantIndex` -- dense upsert/search/scroll with a mandatory,
  server-built ``case_id`` + ``scope_key`` + ``evidence_id IN allowed`` filter
  and row-level post-checks.
- :class:`ScopeManager` -- audited copy-on-disclosure, scope deletion and point
  removal.
- :class:`IndexAuditSink` -- the durable sink every mutation requires.
"""

from __future__ import annotations

from .audit import (
    AuditPhase,
    IndexAuditEvent,
    IndexAuditSink,
    IndexOperation,
    validate_reason_code,
)
from .errors import (
    CaseIndexError,
    CollectionMetadataError,
    IndexAuditError,
    IndexPointError,
    IndexQueryError,
    ScopeError,
)
from .manager import CopyResult, ScopeManager
from .metadata import (
    COLLECTION_KIND,
    COLLECTION_METADATA_KEY,
    COLLECTION_METADATA_SCHEMA_VERSION,
    build_collection_metadata,
    read_collection_embedding_metadata,
)
from .qdrant_index import (
    RESERVED_PAYLOAD_KEYS,
    IndexHit,
    IndexPoint,
    IndexRecord,
    QdrantIndex,
    build_scope_filter,
    point_id_for_chunk,
    validate_chunk_id,
    validate_evidence_ids,
)
from .scope import (
    COLLECTION_NAME_LIMIT,
    ScopeKey,
    ScopeKind,
    validate_case_id,
    validate_collection_prefix,
    validate_principal_id,
)

__all__ = [
    "COLLECTION_KIND",
    "COLLECTION_METADATA_KEY",
    "COLLECTION_METADATA_SCHEMA_VERSION",
    "COLLECTION_NAME_LIMIT",
    "RESERVED_PAYLOAD_KEYS",
    "AuditPhase",
    "CaseIndexError",
    "CollectionMetadataError",
    "CopyResult",
    "IndexAuditError",
    "IndexAuditEvent",
    "IndexAuditSink",
    "IndexHit",
    "IndexOperation",
    "IndexPoint",
    "IndexPointError",
    "IndexQueryError",
    "IndexRecord",
    "QdrantIndex",
    "ScopeError",
    "ScopeKey",
    "ScopeKind",
    "ScopeManager",
    "build_collection_metadata",
    "build_scope_filter",
    "point_id_for_chunk",
    "read_collection_embedding_metadata",
    "validate_case_id",
    "validate_chunk_id",
    "validate_collection_prefix",
    "validate_evidence_ids",
    "validate_principal_id",
    "validate_reason_code",
]
