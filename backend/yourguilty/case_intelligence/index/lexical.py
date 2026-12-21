"""Deterministic exact-token lexical encoder for scoped Qdrant sparse vectors (RAG-004).

Tokens are stored in the same per-scope Qdrant collection as dense vectors under
the named sparse vector ``lexical`` with ``Modifier.IDF`` (BM25-style IDF
weighting computed per scope collection). This avoids duplicating collections or
authorization surfaces: every lexical query flows through the same ``ScopeKey``,
server-built filter, and row-level post-checks as dense retrieval.

The tokenizer preserves exact courtroom identifiers -- timestamps (``21:30``),
exhibit codes (``P-4``, ``D-12``), FIR/case numbers (``FIR-104/2025``), dates
(``2026-12-16``), and statutory references (``s.302``, ``IPC-302``) -- alongside
their normalized alphanumeric sub-tokens.
"""

from __future__ import annotations

import hashlib
import math
import re
import unicodedata
from collections import Counter

from qdrant_client import models

from .errors import IndexQueryError

SPARSE_VECTOR_NAME = "lexical"
LEXICAL_ENCODER_VERSION = "1.0"
_HASH_PREFIX = b"yg-lex-v1:"
_UINT32_BYTES = 4

# Single-pass alternation: keep compound courtroom identifiers intact
# (21:30, 09:15:00, P-4, FIR-104/2025, 2026-12-16, s.302, IPC-302) so they are
# not diluted into noisy numeric fragments (e.g., "21:30" never matches "21:00").
_TOKEN_RE = re.compile(
    r"(?<!\w)[A-Za-z0-9]+(?:[:/.\-][A-Za-z0-9]+)+(?!\w)|[^\W_]+",
    re.UNICODE,
)


def _normalize_text(text: str) -> str:
    """Apply Unicode NFC normalization and case-folding for exact matching."""
    return unicodedata.normalize("NFC", text).casefold()


def tokenize_exact(text: str) -> list[str]:
    """Tokenize text while preserving exact timestamps, codes, dates, and words.

    For example, ``"Exhibit P-4 at 21:30"`` yields
    ``["exhibit", "p-4", "at", "21:30"]`` without splitting ``"21:30"`` or
    ``"p-4"`` into ambiguous fragments.
    """
    if not isinstance(text, str):
        raise TypeError("text must be a string")
    normalized = _normalize_text(text)
    if not normalized.strip():
        return []
    return [match.group(0) for match in _TOKEN_RE.finditer(normalized)]


def token_to_sparse_index(token: str) -> int:
    """Map a normalized token deterministically to a Qdrant uint32 index."""
    if not isinstance(token, str) or not token:
        raise ValueError("token must be a non-empty string")
    digest = hashlib.blake2b(
        _HASH_PREFIX + token.encode("utf-8"),
        digest_size=_UINT32_BYTES,
    ).digest()
    return int.from_bytes(digest, byteorder="big", signed=False)


def encode_sparse_lexical(text: str) -> models.SparseVector:
    """Encode text into a sorted, deduplicated Qdrant sparse vector.

    Term weights use sublinear term frequency ``1.0 + ln(tf)``. Any hash
    collision between distinct tokens sums their weights deterministically.
    Returns an empty sparse vector when text contains no indexable tokens.
    """
    tokens = tokenize_exact(text)
    if not tokens:
        return models.SparseVector(indices=[], values=[])

    counts = Counter(tokens)
    weights_by_index: dict[int, float] = {}
    for token, count in sorted(counts.items()):
        index = token_to_sparse_index(token)
        weight = 1.0 + math.log(count)
        weights_by_index[index] = weights_by_index.get(index, 0.0) + weight

    indices = sorted(weights_by_index)
    values = [weights_by_index[index] for index in indices]
    return models.SparseVector(indices=indices, values=values)


def validate_lexical_query(query_text: str) -> str:
    """Validate a lexical query string or raise :class:`IndexQueryError`."""
    if not isinstance(query_text, str):
        raise IndexQueryError("query_text must be a string")
    return query_text


__all__ = [
    "LEXICAL_ENCODER_VERSION",
    "SPARSE_VECTOR_NAME",
    "encode_sparse_lexical",
    "token_to_sparse_index",
    "tokenize_exact",
    "validate_lexical_query",
]
