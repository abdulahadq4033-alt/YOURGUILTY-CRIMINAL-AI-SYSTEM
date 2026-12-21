"""Typed failures raised by the scoped Qdrant index (RAG-003).

The index distinguishes caller errors (bad scope, bad point, bad query) from an
incompatible collection (a re-index signal) and from an audit failure. Keeping
them separate means retrieval code can decide whether to return an empty result,
refuse a write, or stop the operation without parsing message text.
"""

from __future__ import annotations


class CaseIndexError(Exception):
    """Base class for every scoped-index failure."""


class ScopeError(CaseIndexError, ValueError):
    """A scope is malformed, mixes cases, or cannot be used for this operation."""


class IndexPointError(CaseIndexError, ValueError):
    """A point has an invalid id, vector, text or metadata payload."""


class IndexQueryError(CaseIndexError, ValueError):
    """A search or scroll request has an invalid vector, limit or offset."""


class CollectionMetadataError(CaseIndexError, ValueError):
    """A collection is missing the index marker or contradicts its metadata."""


class IndexAuditError(CaseIndexError, RuntimeError):
    """The required audit sink failed; the guarded operation must not proceed."""


__all__ = [
    "CaseIndexError",
    "CollectionMetadataError",
    "IndexAuditError",
    "IndexPointError",
    "IndexQueryError",
    "ScopeError",
]
