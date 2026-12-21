"""Permission-aware temporal retrieval with clock-offset hypotheses (RAG-010).

All candidate retrieval delegates exclusively to
:class:`PermissionAwareRetrievalService`, so every temporal result inherits the
same scope enforcement, pre/post-rerank ``can_read_chunk`` checks, and
silent-drop contract (INV-01, INV-02, INV-11).

Time semantics reuse ``case_intelligence/provenance/time.py`` (ING-008):
``displayed = true + offset_seconds`` and ``true = displayed - offset_seconds``.
Original displayed timestamps and offset-corrected timestamps are **always**
returned side by side and never conflated.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Literal

from yourguilty.case_intelligence.index import IndexQueryError
from yourguilty.case_intelligence.provenance.time import (
    TimeModelBundle,
    TimeModelError,
    correct_time_value,
    extract_times,
    resolve_time_correction,
    select_clock_offset_hypothesis,
    time_model_from_storage,
)
from yourguilty.domain.models import ClockOffsetHypothesis, TimeValue

from .service import (
    PermissionAwareRetrievalService,
    RetrievalHit,
    RetrievalRequest,
)

MatchedBy = Literal["corrected", "displayed", "extracted"]

_MATCH_FACTOR: dict[MatchedBy, float] = {
    "corrected": 1.0,
    "extracted": 0.85,
    "displayed": 0.75,
}


def _to_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise IndexQueryError("time window datetimes must be timezone-aware")
    return dt.astimezone(UTC)


def _seconds_of_day(dt: datetime) -> int:
    utc = dt.astimezone(UTC)
    return utc.hour * 3600 + utc.minute * 60 + utc.second


@dataclass(frozen=True, slots=True)
class TimeWindow:
    """Temporal constraint expressed as ``[start, end]`` or ``target ± tolerance``."""

    start: datetime | None = None
    end: datetime | None = None
    target: datetime | None = None
    tolerance_seconds: int = 0
    include_displayed: bool = True
    min_confidence: float = 0.0
    match_time_of_day: bool = False
    boost_weight: float = 0.5

    def __post_init__(self) -> None:
        if isinstance(self.tolerance_seconds, bool) or not isinstance(self.tolerance_seconds, int):
            raise IndexQueryError("tolerance_seconds must be a non-negative integer")
        if self.tolerance_seconds < 0:
            raise IndexQueryError("tolerance_seconds must be a non-negative integer")
        if (
            isinstance(self.min_confidence, bool)
            or not isinstance(self.min_confidence, (int, float))
            or not math.isfinite(float(self.min_confidence))
            or not 0.0 <= float(self.min_confidence) <= 1.0
        ):
            raise IndexQueryError("min_confidence must be between 0.0 and 1.0")
        if (
            isinstance(self.boost_weight, bool)
            or not isinstance(self.boost_weight, (int, float))
            or not math.isfinite(float(self.boost_weight))
            or float(self.boost_weight) < 0.0
        ):
            raise IndexQueryError("boost_weight must be a finite non-negative number")

        if self.target is not None:
            if self.start is not None or self.end is not None:
                raise IndexQueryError("specify either target or start/end, not both")
            target_utc = _to_utc(self.target)
            delta = timedelta(seconds=self.tolerance_seconds)
            object.__setattr__(self, "target", target_utc)
            object.__setattr__(self, "start", target_utc - delta)
            object.__setattr__(self, "end", target_utc + delta)
        else:
            if self.start is None and self.end is None:
                raise IndexQueryError("TimeWindow requires target or at least one of start/end")
            if self.start is not None:
                object.__setattr__(self, "start", _to_utc(self.start))
            if self.end is not None:
                object.__setattr__(self, "end", _to_utc(self.end))
            if self.start is not None and self.end is not None and self.start > self.end:
                raise IndexQueryError("TimeWindow start must not be after end")

    def matches(self, candidate: datetime) -> bool:
        """Return whether *candidate* falls within this window."""
        cand_utc = _to_utc(candidate)
        if self.match_time_of_day:
            cand_sec = _seconds_of_day(cand_utc)
            start_sec = _seconds_of_day(self.start) if self.start is not None else 0
            end_sec = _seconds_of_day(self.end) if self.end is not None else 86_399
            if start_sec <= end_sec:
                return start_sec <= cand_sec <= end_sec
            # Overnight wrap-around window (e.g. 23:30..00:30).
            return cand_sec >= start_sec or cand_sec <= end_sec

        if self.start is not None and cand_utc < self.start:
            return False
        if self.end is not None and cand_utc > self.end:
            return False
        return True


@dataclass(frozen=True, slots=True)
class TemporalMatch:
    """One timestamp match preserving displayed and corrected times separately."""

    matched_by: MatchedBy
    displayed_time: datetime | None
    corrected_time: datetime | None
    offset_seconds: int | None
    hypothesis_basis: str | None
    time_confidence: float


@dataclass(frozen=True, slots=True)
class TemporalHit:
    """Authorized retrieval hit enriched with explicit temporal provenance."""

    hit: RetrievalHit
    score: float
    base_score: float
    matched: bool
    matches: tuple[TemporalMatch, ...]
    displayed_time: datetime | None
    corrected_time: datetime | None
    offset_seconds: int | None
    time_confidence: float | None


@dataclass(frozen=True, slots=True)
class TemporalResponse:
    """Uniform temporal retrieval output without exclusion counts or reasons."""

    hits: tuple[TemporalHit, ...]
    rerank_applied: bool = False
    rerank_latency_ms: float | None = None


def _parse_bundle(payload: Mapping[str, object]) -> TimeModelBundle | None:
    raw = payload.get("time_model")
    if not isinstance(raw, Mapping):
        return None
    try:
        return time_model_from_storage(raw)
    except (TimeModelError, ValueError, TypeError):
        return None


def _matches_for_time_value(
    value: TimeValue,
    *,
    window: TimeWindow,
    evidence_id: str,
    hypotheses: Sequence[ClockOffsetHypothesis],
    source_kind: Literal["displayed", "extracted"],
) -> list[TemporalMatch]:
    found: list[TemporalMatch] = []
    if value.confidence >= window.min_confidence and window.matches(value.value):
        if source_kind == "extracted" or window.include_displayed:
            found.append(
                TemporalMatch(
                    matched_by=source_kind,
                    displayed_time=value.value.astimezone(UTC),
                    corrected_time=None,
                    offset_seconds=None,
                    hypothesis_basis=None,
                    time_confidence=value.confidence,
                )
            )
    selected = select_clock_offset_hypothesis(
        hypotheses,
        evidence_id=evidence_id,
        min_confidence=window.min_confidence,
    )
    if selected is not None:
        correction = correct_time_value(value, selected)
        if (
            correction.corrected.confidence >= window.min_confidence
            and window.matches(correction.corrected.value)
        ):
            found.append(
                TemporalMatch(
                    matched_by="corrected",
                    displayed_time=correction.displayed_time.value.astimezone(UTC),
                    corrected_time=correction.corrected_time.value.astimezone(UTC),
                    offset_seconds=correction.offset_seconds,
                    hypothesis_basis=correction.hypothesis.basis,
                    time_confidence=correction.corrected.confidence,
                )
            )
    return found


def _evaluate_hit(
    hit: RetrievalHit,
    *,
    window: TimeWindow,
    hypotheses: Sequence[ClockOffsetHypothesis],
    reference_date: date | None,
) -> list[TemporalMatch]:
    matches: list[TemporalMatch] = []
    bundle = _parse_bundle(hit.payload)

    if bundle is not None:
        combined_hypotheses = tuple(bundle.offset_hypotheses) + tuple(hypotheses)
        correction = resolve_time_correction(
            bundle.timestamps,
            combined_hypotheses,
            evidence_id=hit.evidence_id,
            min_confidence=window.min_confidence,
        )
        if correction is not None and window.matches(correction.corrected.value):
            matches.append(
                TemporalMatch(
                    matched_by="corrected",
                    displayed_time=correction.displayed_time.value.astimezone(UTC),
                    corrected_time=correction.corrected_time.value.astimezone(UTC),
                    offset_seconds=correction.offset_seconds,
                    hypothesis_basis=correction.hypothesis.basis,
                    time_confidence=correction.corrected.confidence,
                )
            )
        displayed = bundle.timestamps.displayed_time
        if (
            displayed is not None
            and window.include_displayed
            and displayed.confidence >= window.min_confidence
            and window.matches(displayed.value)
        ):
            matches.append(
                TemporalMatch(
                    matched_by="displayed",
                    displayed_time=displayed.value.astimezone(UTC),
                    corrected_time=None,
                    offset_seconds=None,
                    hypothesis_basis=None,
                    time_confidence=displayed.confidence,
                )
            )
        for extracted_item in bundle.timestamps.extracted_time:
            matches.extend(
                _matches_for_time_value(
                    extracted_item.time,
                    window=window,
                    evidence_id=hit.evidence_id,
                    hypotheses=combined_hypotheses,
                    source_kind="extracted",
                )
            )
        return matches

    # Fallback: extract explicit timestamps from the authorized chunk text.
    extracted = extract_times(
        hit.text,
        source=f"chunk:{hit.chunk_id}",
        reference=reference_date,
        default_tz="UTC",
    )
    for item in extracted:
        matches.extend(
            _matches_for_time_value(
                item.time,
                window=window,
                evidence_id=hit.evidence_id,
                hypotheses=hypotheses,
                source_kind="extracted",
            )
        )
    return matches


class TemporalRetriever:
    """Filter/boost authorized retrieval hits by event time and offset hypotheses."""

    def __init__(self, retrieval_service: PermissionAwareRetrievalService) -> None:
        if not isinstance(retrieval_service, PermissionAwareRetrievalService):
            raise TypeError("retrieval_service must be a PermissionAwareRetrievalService")
        self._service = retrieval_service

    def retrieve(
        self,
        request: RetrievalRequest,
        *,
        window: TimeWindow,
        hypotheses: Sequence[ClockOffsetHypothesis] = (),
        reference_date: date | None = None,
        query_vector: Sequence[float] | None = None,
        filter_unmatched: bool = True,
    ) -> TemporalResponse:
        """Retrieve authorized hits and apply temporal matching with offset corrections."""
        if not isinstance(window, TimeWindow):
            raise TypeError("window must be a TimeWindow")

        base_resp = self._service.retrieve(request, query_vector=query_vector)
        if not base_resp.hits:
            return TemporalResponse(
                hits=(),
                rerank_applied=base_resp.rerank_applied,
                rerank_latency_ms=base_resp.rerank_latency_ms,
            )

        results: list[TemporalHit] = []
        for hit in base_resp.hits:
            matches = _evaluate_hit(
                hit,
                window=window,
                hypotheses=hypotheses,
                reference_date=reference_date,
            )
            if not matches and filter_unmatched:
                continue

            if matches:
                best = max(
                    matches,
                    key=lambda m: (
                        _MATCH_FACTOR[m.matched_by] * m.time_confidence,
                        1 if m.matched_by == "corrected" else 0,
                    ),
                )
                boost = window.boost_weight * _MATCH_FACTOR[best.matched_by] * best.time_confidence
                results.append(
                    TemporalHit(
                        hit=hit,
                        score=hit.score + boost,
                        base_score=hit.score,
                        matched=True,
                        matches=tuple(matches),
                        displayed_time=best.displayed_time,
                        corrected_time=best.corrected_time,
                        offset_seconds=best.offset_seconds,
                        time_confidence=best.time_confidence,
                    )
                )
            else:
                results.append(
                    TemporalHit(
                        hit=hit,
                        score=hit.score,
                        base_score=hit.score,
                        matched=False,
                        matches=(),
                        displayed_time=None,
                        corrected_time=None,
                        offset_seconds=None,
                        time_confidence=None,
                    )
                )

        results.sort(key=lambda item: (-item.score, item.hit.chunk_id))
        return TemporalResponse(
            hits=tuple(results),
            rerank_applied=base_resp.rerank_applied,
            rerank_latency_ms=base_resp.rerank_latency_ms,
        )


__all__ = [
    "MatchedBy",
    "TemporalHit",
    "TemporalMatch",
    "TemporalResponse",
    "TemporalRetriever",
    "TimeWindow",
]
