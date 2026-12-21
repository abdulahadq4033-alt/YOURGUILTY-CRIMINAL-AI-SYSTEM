"""Citation building and normalized/OCR-tolerant quote verification (RAG-013).

A citation must point to an exact evidence item, locator, and verbatim quote of
at most 200 characters (matching :class:`yourguilty.case_intelligence.schemas.Citation`).
Fabricated quotes fail verification deterministically.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Literal

from yourguilty.case_intelligence.schemas import Citation
from yourguilty.domain.models import Locator

MAX_QUOTE_CHARS = 200
DEFAULT_OCR_SIMILARITY_THRESHOLD = 0.88

MatchKind = Literal["exact", "normalized", "ocr_fuzzy", "not_found"]

_DEHYPHEN_RE = re.compile(r"([A-Za-z0-9])-\s*\r?\n\s*([A-Za-z0-9])")
_WHITESPACE_RE = re.compile(r"\s+")
_PUNCT_MAP = str.maketrans(
    {
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2013": "-",
        "\u2014": "-",
        "\u00a0": " ",
    }
)


class CitationError(ValueError):
    """Raised when a quote exceeds bounds or fails source verification."""


@dataclass(frozen=True, slots=True)
class QuoteVerification:
    """Outcome of verifying a quote span against its source text."""

    verified: bool
    match_kind: MatchKind
    similarity: float
    normalized_quote: str


@dataclass(frozen=True, slots=True)
class BuiltCitation:
    """Validated :class:`Citation` paired with its verification record."""

    citation: Citation
    verification: QuoteVerification


def normalize_for_quote_match(text: str) -> str:
    """Normalize typography, hyphenated line breaks, case, and whitespace."""
    normalized = unicodedata.normalize("NFKC", text).translate(_PUNCT_MAP)
    normalized = _DEHYPHEN_RE.sub(r"\1\2", normalized)
    normalized = _WHITESPACE_RE.sub(" ", normalized).strip().casefold()
    return normalized


def _ocr_fold(text: str) -> str:
    """Fold common OCR character confusions for bounded fuzzy verification."""
    folded = normalize_for_quote_match(text)
    folded = folded.replace("rn", "m").replace("vv", "w")
    folded = folded.replace("0", "o").replace("1", "l").replace("|", "l")
    return folded


def verify_quote_in_source(
    quote: str,
    source_text: str,
    *,
    allow_ocr_tolerance: bool = False,
    ocr_similarity_threshold: float = DEFAULT_OCR_SIMILARITY_THRESHOLD,
) -> QuoteVerification:
    """Verify whether *quote* is grounded in *source_text*.

    Checks exact substring first, then normalized substring (smart quotes,
    dashes, line-break hyphenation, whitespace), and optionally OCR-folded
    window similarity above *ocr_similarity_threshold*.
    """
    if not isinstance(quote, str) or not isinstance(source_text, str):
        raise CitationError("quote and source_text must be strings")
    if not 0.0 < ocr_similarity_threshold <= 1.0:
        raise CitationError("ocr_similarity_threshold must be in (0.0, 1.0]")

    norm_quote = normalize_for_quote_match(quote)
    norm_source = normalize_for_quote_match(source_text)
    if not norm_quote or not norm_source:
        return QuoteVerification(
            verified=False,
            match_kind="not_found",
            similarity=0.0,
            normalized_quote=norm_quote,
        )

    if quote in source_text:
        return QuoteVerification(
            verified=True,
            match_kind="exact",
            similarity=1.0,
            normalized_quote=norm_quote,
        )

    if norm_quote in norm_source:
        return QuoteVerification(
            verified=True,
            match_kind="normalized",
            similarity=1.0,
            normalized_quote=norm_quote,
        )

    if not allow_ocr_tolerance:
        return QuoteVerification(
            verified=False,
            match_kind="not_found",
            similarity=0.0,
            normalized_quote=norm_quote,
        )

    folded_q = _ocr_fold(quote)
    folded_s = _ocr_fold(source_text)
    if folded_q in folded_s:
        return QuoteVerification(
            verified=True,
            match_kind="ocr_fuzzy",
            similarity=1.0,
            normalized_quote=norm_quote,
        )

    q_len = len(folded_q)
    if len(folded_s) <= q_len:
        best = SequenceMatcher(None, folded_q, folded_s).ratio()
    else:
        best = 0.0
        step = max(1, min(4, q_len // 12))
        for start in range(0, len(folded_s) - q_len + 1, step):
            window = folded_s[start : start + q_len]
            ratio = SequenceMatcher(None, folded_q, window).ratio()
            if ratio > best:
                best = ratio
            if best >= 0.999:
                break

    verified = best >= ocr_similarity_threshold
    return QuoteVerification(
        verified=verified,
        match_kind="ocr_fuzzy" if verified else "not_found",
        similarity=round(best, 4),
        normalized_quote=norm_quote,
    )


def _auto_excerpt(source_text: str, max_chars: int) -> str:
    cleaned = _WHITESPACE_RE.sub(" ", source_text).strip()
    if not cleaned:
        raise CitationError("cannot build a citation from blank source text")
    if len(cleaned) <= max_chars:
        return cleaned
    cut = cleaned[:max_chars]
    last_space = cut.rfind(" ")
    if last_space >= max_chars // 2:
        return cut[:last_space].rstrip()
    return cut.rstrip()


def build_citation(
    *,
    evidence_id: str,
    locator: Locator,
    source_text: str,
    quote: str | None = None,
    max_chars: int = MAX_QUOTE_CHARS,
    allow_ocr_tolerance: bool = False,
    ocr_similarity_threshold: float = DEFAULT_OCR_SIMILARITY_THRESHOLD,
    require_verified: bool = True,
) -> BuiltCitation:
    """Build a bounded (<=200 char) :class:`Citation` and verify it against source text."""
    if not 1 <= max_chars <= MAX_QUOTE_CHARS:
        raise CitationError(f"max_chars must be between 1 and {MAX_QUOTE_CHARS}")
    if quote is None:
        resolved_quote = _auto_excerpt(source_text, max_chars)
    else:
        if not isinstance(quote, str) or not quote.strip():
            raise CitationError("citation quote must be a non-blank string")
        resolved_quote = quote.strip()
        if len(resolved_quote) > max_chars:
            raise CitationError(f"citation quote exceeds maximum length of {max_chars} characters")

    verification = verify_quote_in_source(
        resolved_quote,
        source_text,
        allow_ocr_tolerance=allow_ocr_tolerance,
        ocr_similarity_threshold=ocr_similarity_threshold,
    )
    if require_verified and not verification.verified:
        raise CitationError(
            f"citation quote failed verification against evidence {evidence_id!r}"
        )

    citation = Citation(
        evidence_id=evidence_id,
        locator=locator,
        quote=resolved_quote,
    )
    return BuiltCitation(citation=citation, verification=verification)


__all__ = [
    "DEFAULT_OCR_SIMILARITY_THRESHOLD",
    "MAX_QUOTE_CHARS",
    "BuiltCitation",
    "CitationError",
    "MatchKind",
    "QuoteVerification",
    "build_citation",
    "normalize_for_quote_match",
    "verify_quote_in_source",
]
