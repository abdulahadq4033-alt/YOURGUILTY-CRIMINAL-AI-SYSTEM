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
from .lexical import (
    LEXICAL_ENCODER_VERSION,
    SPARSE_VECTOR_NAME,
    encode_sparse_lexical,
    token_to_sparse_index,
    tokenize_exact,
    validate_lexical_query,
)
from .manager import CopyResult, ScopeManager
from .metadata import (
    COLLECTION_KIND,
    COLLECTION_METADATA_KEY,
    COLLECTION_METADATA_SCHEMA_VERSION,
    build_collection_metadata,
    read_collection_embedding_metadata,
)
from .pipeline import (
    IndexBatchResult,
    IndexingError,
    IndexingLabelError,
    IndexingPipeline,
    LoggingIndexAuditSink,
    ReindexResult,
    resolve_scopes_for_label,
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
    "LEXICAL_ENCODER_VERSION",
    "RESERVED_PAYLOAD_KEYS",
    "SPARSE_VECTOR_NAME",
    "AuditPhase",
    "CaseIndexError",
    "CollectionMetadataError",
    "CopyResult",
    "IndexAuditError",
    "IndexAuditEvent",
    "IndexAuditSink",
    "IndexBatchResult",
    "IndexHit",
    "IndexOperation",
    "IndexPoint",
    "IndexPointError",
    "IndexQueryError",
    "IndexRecord",
    "IndexingError",
    "IndexingLabelError",
    "IndexingPipeline",
    "LoggingIndexAuditSink",
    "QdrantIndex",
    "ReindexResult",
    "ScopeError",
    "ScopeKey",
    "ScopeKind",
    "ScopeManager",
    "build_collection_metadata",
    "build_scope_filter",
    "encode_sparse_lexical",
    "point_id_for_chunk",
    "read_collection_embedding_metadata",
    "resolve_scopes_for_label",
    "token_to_sparse_index",
    "tokenize_exact",
    "validate_case_id",
    "validate_chunk_id",
    "validate_collection_prefix",
    "validate_evidence_ids",
    "validate_lexical_query",
    "validate_principal_id",
    "validate_reason_code",
]
