"""Context assembly, citation construction, and quote verification."""

from .assemble import (
    DEFAULT_TOKEN_BUDGET,
    AssembledContext,
    ContextPassage,
    assemble_context,
    build_passage_header,
    estimate_tokens,
)
from .citations import (
    DEFAULT_OCR_SIMILARITY_THRESHOLD,
    MAX_QUOTE_CHARS,
    BuiltCitation,
    CitationError,
    MatchKind,
    QuoteVerification,
    build_citation,
    normalize_for_quote_match,
    verify_quote_in_source,
)

__all__ = [
    "DEFAULT_OCR_SIMILARITY_THRESHOLD",
    "DEFAULT_TOKEN_BUDGET",
    "MAX_QUOTE_CHARS",
    "AssembledContext",
    "BuiltCitation",
    "CitationError",
    "ContextPassage",
    "MatchKind",
    "QuoteVerification",
    "assemble_context",
    "build_citation",
    "build_passage_header",
    "estimate_tokens",
    "normalize_for_quote_match",
    "verify_quote_in_source",
]
