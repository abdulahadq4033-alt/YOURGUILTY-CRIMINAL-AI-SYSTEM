"""Evidence time-model parsing, storage, and correction helpers (ING-008).

This module builds on the immutable domain models from FND-007
(:class:`TimeValue`, :class:`ExtractedTime`, :class:`TimeSet`,
:class:`ClockOffsetHypothesis`, :class:`Provenance`) and adds the operational
pieces required by ``docs/rag/EVIDENCE_PROVENANCE.md``:

- **Parsing with confidence**: :func:`parse_time_value` parses bounded,
  explicit timestamp formats into a :class:`TimeValue` carrying precision,
  timezone label, confidence, and source. :func:`extract_times` scans bounded
  content and returns :class:`ExtractedTime` records with line locators and
  verbatim raw text.
- **Storage**: the DB-003 schema keeps evidence-version times in separate
  columns (``recorded_at``, ``document_created_at``, ``uploaded_at``) and has no
  table for clock-offset hypotheses. Displayed/extracted/event times and
  hypotheses therefore live in the existing JSON metadata payloads (chunk
  metadata, observation provenance, or ``events_timeline.source_ref``).
  :func:`time_model_to_storage`/:func:`time_model_from_storage` provide strict
  JSON-dict round trips for those payloads, and
  :func:`build_timeline_time_fields` maps a bundle onto the existing
  ``events_timeline`` columns. :func:`format_clock_offset_note` formats the
  existing ``evidence_versions.clock_offset_note`` text column.
- **Offset hypotheses with provenance**: :func:`create_clock_offset_hypothesis`
  requires support references, and :func:`provenance_for_hypothesis` builds a
  :class:`Provenance` chain that lists the hypothesis evidence and support
  refs as inputs.
- **Non-destructive correction**: :func:`correct_time_value`,
  :func:`correct_displayed_time`, and :func:`resolve_time_correction` compute a
  corrected time while keeping the original displayed time untouched;
  :class:`TimeCorrection` carries both side by side.

Sign convention
---------------
``ClockOffsetHypothesis.offset_seconds`` is the amount the evidence's displayed
clock is **ahead of** true/reference time::

    displayed = true + offset_seconds
    true = displayed - offset_seconds

A CCTV clock running 15 minutes ahead has ``offset_seconds = 900``; a displayed
reading of 21:45 corrects to 21:30. A clock running behind has a negative
offset. No function in this module mutates a supplied ``TimeSet`` or
``TimeValue``; corrections always produce new objects.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta, timezone, tzinfo
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, ValidationError, model_validator

from yourguilty.domain.enums import ProvenanceProducer, TimePrecision
from yourguilty.domain.models import (
    ClockOffsetHypothesis,
    EvidenceRef,
    ExtractedTime,
    Locator,
    Provenance,
    TimeSet,
    TimeValue,
)

#: Maximum characters accepted by the single-value parser.
MAX_TIME_TEXT_CHARS = 512
#: Default bound on content scanned by :func:`extract_times`.
DEFAULT_MAX_EXTRACT_SCAN_CHARS = 100_000
#: Default cap on records returned by :func:`extract_times`.
DEFAULT_MAX_EXTRACTED_TIMES = 100

# Sentinel date for time-of-day-only values when callers do not pass a
# reference date. Precision remains hour/minute/second so the day is not
# interpreted as evidence.
_DEFAULT_REFERENCE_DATE = date(1970, 1, 1)

_ISO_DATE = r"\d{4}-\d{2}-\d{2}"
_ISO_TIME = r"\d{1,2}:\d{2}(?::\d{2}(?:\.\d{1,6})?)?"

_FULL_ISO_RE = re.compile(
    rf"^(?P<date>{_ISO_DATE})"
    rf"(?:[T ](?P<time>{_ISO_TIME})(?P<ampm>\s*[AaPp][Mm])?(?P<tz>Z|[+-]\d{{2}}:\d{{2}})?)?$"
)
_FULL_TWELVE_HOUR_RE = re.compile(
    r"^(?P<hour>0?[1-9]|1[0-2])"
    r"(?::(?P<minute>[0-5]\d))?"
    r"(?::(?P<second>[0-5]\d))?"
    r"\s*(?P<ampm>[AaPp][Mm])$"
)
_FULL_TWENTY_FOUR_HOUR_RE = re.compile(
    r"^(?P<hour>[01]?\d|2[0-3]):(?P<minute>[0-5]\d)(?::(?P<second>[0-5]\d))?$"
)

_ISO_COMBINED_RE = re.compile(
    rf"(?P<date>{_ISO_DATE})"
    rf"(?:[T ](?P<time>{_ISO_TIME})(?P<ampm>\s*[AaPp][Mm])?(?P<tz>Z|[+-]\d{{2}}:\d{{2}})?)?"
    r"(?!\d)"
)
_TWELVE_HOUR_RE = re.compile(
    r"(?<![\d:])(?P<hour>0?[1-9]|1[0-2])"
    r"(?::(?P<minute>[0-5]\d))?"
    r"(?::(?P<second>[0-5]\d))?"
    r"\s*(?P<ampm>[AaPp][Mm])\b"
)
_TWENTY_FOUR_HOUR_RE = re.compile(
    r"(?<![\d:\-])(?P<hour>[01]?\d|2[0-3]):(?P<minute>[0-5]\d)(?::(?P<second>[0-5]\d))?(?![\d:])"
)


class TimeModelError(ValueError):
    """Invalid time-model parsing, storage, or hypothesis input."""


class TimeCorrection(BaseModel):
    """A computed clock-offset correction that preserves the original value.

    ``original`` is the unchanged displayed/observed value; ``corrected`` is a
    new :class:`TimeValue` produced by subtracting the hypothesis offset.
    ``displayed_time`` and ``corrected_time`` expose the provenance vocabulary
    as read-only aliases.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    original: TimeValue
    corrected: TimeValue
    offset_seconds: int
    hypothesis: ClockOffsetHypothesis

    @model_validator(mode="after")
    def _check_offset_matches_hypothesis(self) -> TimeCorrection:
        if self.offset_seconds != self.hypothesis.offset_seconds:
            raise ValueError("offset_seconds must match hypothesis.offset_seconds")
        return self

    @property
    def displayed_time(self) -> TimeValue:
        """Return the original displayed/observed time (never overwritten)."""
        return self.original

    @property
    def original_time(self) -> TimeValue:
        """Return the original displayed/observed time (never overwritten)."""
        return self.original

    @property
    def corrected_time(self) -> TimeValue:
        """Return the computed corrected time."""
        return self.corrected

    @property
    def support_refs(self) -> tuple[EvidenceRef, ...]:
        """Return the hypothesis support references carried by this correction."""
        return self.hypothesis.support_refs


class TimeModelBundle(BaseModel):
    """Stored time model: separate timestamps plus offset hypotheses."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    timestamps: TimeSet
    offset_hypotheses: tuple[ClockOffsetHypothesis, ...] = ()


@dataclass(frozen=True)
class TimelineTimeFields:
    """Column values for an ``events_timeline`` row with both times preserved."""

    t_original: datetime
    t_displayed: datetime | None
    t_confidence: float | None
    source_ref: dict[str, Any]


# --------------------------------------------------------------------- parsing


def _validate_confidence(confidence: float) -> float:
    """Validate a confidence value within ``[0, 1]`` and return a float."""
    if isinstance(confidence, bool) or not isinstance(confidence, (int, float)):
        raise TimeModelError("confidence must be a number within [0, 1]")
    value = float(confidence)
    if not 0.0 <= value <= 1.0:
        raise TimeModelError("confidence must be within [0, 1]")
    return value


def _resolve_default_tz(default_tz: str | None) -> tzinfo | None:
    """Resolve ``UTC``/``Z`` or an IANA name to a tzinfo object."""
    if default_tz is None:
        return None
    if not isinstance(default_tz, str) or not default_tz.strip():
        raise TimeModelError("default_tz must be a non-empty timezone name")
    name = default_tz.strip()
    if name.upper() in {"UTC", "Z"}:
        return UTC
    try:
        return ZoneInfo(name)
    except ZoneInfoNotFoundError as exc:
        raise TimeModelError(f"Unknown timezone: {default_tz!r}") from exc


def _tz_label(value_tz: tzinfo | None) -> str | None:
    """Return a compact, stable label for a tzinfo (UTC, key, or offset)."""
    if value_tz is None:
        return None
    key = getattr(value_tz, "key", None)
    if isinstance(key, str) and key:
        return key
    name = value_tz.tzname(None)
    if name in {"UTC", "UTC+00:00", "GMT"}:
        return "UTC"
    offset = value_tz.utcoffset(None)
    if offset is not None:
        total_seconds = int(offset.total_seconds())
        sign = "+" if total_seconds >= 0 else "-"
        total_seconds = abs(total_seconds)
        hours, remainder = divmod(total_seconds, 3600)
        minutes = remainder // 60
        return f"{sign}{hours:02d}:{minutes:02d}"
    return name


def _reference_parts(reference: date | datetime | None) -> tuple[date, tzinfo | None]:
    """Return the calendar date and optional tzinfo carried by a reference."""
    if reference is None:
        return _DEFAULT_REFERENCE_DATE, None
    if isinstance(reference, datetime):
        return reference.date(), reference.tzinfo
    if isinstance(reference, date):
        return reference, None
    raise TimeModelError("reference must be a date, datetime, or None")


def _parse_tz_group(tz_text: str) -> tzinfo:
    """Parse ``Z`` or ``±HH:MM`` from an ISO timezone suffix."""
    if tz_text == "Z":
        return UTC
    sign = 1 if tz_text[0] == "+" else -1
    hours_text, minutes_text = tz_text[1:].split(":")
    hours = int(hours_text)
    minutes = int(minutes_text)
    if hours > 23 or minutes > 59:
        raise TimeModelError(f"Invalid timezone offset: {tz_text!r}")
    return timezone(sign * timedelta(hours=hours, minutes=minutes))


def _clock_time_from_parts(
    hour: int,
    minute: int | None,
    second_text: str | None,
) -> time:
    """Build a ``time`` from parsed clock components with range checks."""
    if minute is None:
        minute = 0
    second = 0
    microsecond = 0
    if second_text is not None:
        if "." in second_text:
            whole, fraction = second_text.split(".", 1)
            second = int(whole)
            microsecond = int(fraction.ljust(6, "0")[:6])
        else:
            second = int(second_text)
    try:
        return time(hour=hour, minute=minute, second=second, microsecond=microsecond)
    except ValueError as exc:
        raise TimeModelError(f"Invalid clock time: {exc}") from exc


def _apply_twelve_hour(hour: int, ampm: str) -> int:
    """Convert a 12-hour clock hour plus AM/PM marker to 0..23."""
    marker = ampm.strip().upper()
    if marker == "AM":
        return 0 if hour == 12 else hour
    if marker == "PM":
        return 12 if hour == 12 else hour + 12
    raise TimeModelError(f"Invalid AM/PM marker: {ampm!r}")


def _parse_clock_text(
    time_text: str,
    *,
    ampm: str | None,
) -> tuple[int, int | None, str | None, TimePrecision]:
    """Parse ``H:MM[:SS[.fff]]`` with optional AM/PM into components."""
    parts = time_text.split(":")
    if len(parts) not in {2, 3}:
        raise TimeModelError(f"Unsupported time format: {time_text!r}")
    try:
        hour = int(parts[0])
        minute = int(parts[1])
    except ValueError as exc:
        raise TimeModelError(f"Invalid hour/minute in time: {time_text!r}") from exc
    second_text = parts[2] if len(parts) == 3 else None
    if ampm is not None:
        if not 1 <= hour <= 12:
            raise TimeModelError(f"12-hour clock hour out of range: {hour}")
        hour = _apply_twelve_hour(hour, ampm)
    if second_text is not None:
        precision = TimePrecision.SECOND
    else:
        precision = TimePrecision.MINUTE
    # Validate minute/second ranges through time construction later.
    return hour, minute, second_text, precision


def _combine_reference(
    ref_date: date,
    clock: time,
    tz_value: tzinfo | None,
) -> datetime:
    """Combine a reference date and clock time into a datetime."""
    combined = datetime.combine(ref_date, clock)
    return combined.replace(tzinfo=tz_value) if tz_value is not None else combined


def _parse_single_time(
    cleaned: str,
    *,
    reference: date | datetime | None,
    default_tz: tzinfo | None,
) -> tuple[datetime, str | None, TimePrecision]:
    """Parse one supported timestamp string into datetime, tz label, precision."""
    ref_date, reference_tz = _reference_parts(reference)
    tz_value = default_tz or reference_tz

    iso_match = _FULL_ISO_RE.fullmatch(cleaned)
    if iso_match is not None:
        try:
            parsed_date = date.fromisoformat(iso_match.group("date"))
        except ValueError as exc:
            raise TimeModelError(f"Invalid calendar date: {cleaned!r}") from exc
        time_text = iso_match.group("time")
        if time_text is None:
            midnight = time(0, 0)
            tz_for_date = default_tz if default_tz is not None else reference_tz
            dt = _combine_reference(parsed_date, midnight, tz_for_date)
            return dt, _tz_label(dt.tzinfo), TimePrecision.DAY
        hour, minute, second_text, precision = _parse_clock_text(
            time_text,
            ampm=iso_match.group("ampm"),
        )
        clock = _clock_time_from_parts(hour, minute, second_text)
        tz_group = iso_match.group("tz")
        resolved_tz: tzinfo | None
        if tz_group is not None:
            resolved_tz = _parse_tz_group(tz_group)
        else:
            resolved_tz = tz_value
        dt = _combine_reference(parsed_date, clock, resolved_tz)
        return dt, _tz_label(dt.tzinfo), precision

    twelve_match = _FULL_TWELVE_HOUR_RE.fullmatch(cleaned)
    if twelve_match is not None:
        hour = _apply_twelve_hour(int(twelve_match.group("hour")), twelve_match.group("ampm"))
        minute_text = twelve_match.group("minute")
        second_text = twelve_match.group("second")
        clock = _clock_time_from_parts(
            hour,
            int(minute_text) if minute_text is not None else None,
            second_text,
        )
        if second_text is not None:
            precision = TimePrecision.SECOND
        elif minute_text is not None:
            precision = TimePrecision.MINUTE
        else:
            precision = TimePrecision.HOUR
        dt = _combine_reference(ref_date, clock, tz_value)
        return dt, _tz_label(dt.tzinfo), precision

    twenty_four_match = _FULL_TWENTY_FOUR_HOUR_RE.fullmatch(cleaned)
    if twenty_four_match is not None:
        second_text = twenty_four_match.group("second")
        clock = _clock_time_from_parts(
            int(twenty_four_match.group("hour")),
            int(twenty_four_match.group("minute")),
            second_text,
        )
        precision = TimePrecision.SECOND if second_text is not None else TimePrecision.MINUTE
        dt = _combine_reference(ref_date, clock, tz_value)
        return dt, _tz_label(dt.tzinfo), precision

    raise TimeModelError(
        f"Unsupported time format: {cleaned!r}; expected ISO date/datetime, "
        "HH:MM[:SS], or H[:MM[:SS]] AM/PM"
    )


def parse_time_value(
    text: str,
    *,
    source: str,
    confidence: float = 0.9,
    reference: date | datetime | None = None,
    default_tz: str | None = None,
) -> TimeValue:
    """Parse one timestamp string into a confidence-bearing :class:`TimeValue`.

    Supported forms are ISO dates (``YYYY-MM-DD``, precision ``day``), ISO
    datetimes with optional ``T``/space separator, fractional seconds, and
    ``Z``/``±HH:MM`` offsets, 24-hour clock times (``HH:MM[:SS]``), and 12-hour
    clock times (``H[:MM[:SS]] AM/PM``). Time-only values are placed on the
    ``reference`` date (default ``1970-01-01`` sentinel) and inherit the
    reference datetime's timezone when one is present. ``default_tz`` accepts
    ``UTC``/``Z`` or an IANA zone name and localizes naive results.
    """
    if not isinstance(text, str):
        raise TimeModelError("time text must be a string")
    cleaned = text.strip()
    if not cleaned:
        raise TimeModelError("time text must not be empty")
    if len(cleaned) > MAX_TIME_TEXT_CHARS:
        raise TimeModelError(f"time text exceeds {MAX_TIME_TEXT_CHARS} characters")
    validated_confidence = _validate_confidence(confidence)
    resolved_tz = _resolve_default_tz(default_tz)
    parsed_value, tz_label, precision = _parse_single_time(
        cleaned,
        reference=reference,
        default_tz=resolved_tz,
    )
    try:
        return TimeValue(
            value=parsed_value,
            tz=tz_label,
            precision=precision,
            confidence=validated_confidence,
            source=source,
        )
    except ValidationError as exc:
        raise TimeModelError(f"Invalid time value: {exc}") from exc


def try_parse_time_value(
    text: str,
    *,
    source: str,
    confidence: float = 0.9,
    reference: date | datetime | None = None,
    default_tz: str | None = None,
) -> TimeValue | None:
    """Like :func:`parse_time_value` but return ``None`` for invalid input."""
    try:
        return parse_time_value(
            text,
            source=source,
            confidence=confidence,
            reference=reference,
            default_tz=default_tz,
        )
    except TimeModelError:
        return None


def extract_times(
    content: str,
    *,
    source: str,
    confidence: float = 0.8,
    reference: date | datetime | None = None,
    default_tz: str | None = None,
    max_results: int = DEFAULT_MAX_EXTRACTED_TIMES,
    max_scan_chars: int = DEFAULT_MAX_EXTRACT_SCAN_CHARS,
) -> tuple[ExtractedTime, ...]:
    """Extract bounded timestamp occurrences from untrusted content.

    The scan covers at most ``max_scan_chars`` characters and returns at most
    ``max_results`` records in document order, satisfying the parser-limit
    constraint. Overlapping matches prefer the longest (for example an ISO
    datetime wins over its date-only prefix). Each record includes a line
    :class:`Locator` and the verbatim raw text.
    """
    if not isinstance(content, str):
        raise TimeModelError("content must be a string")
    validated_confidence = _validate_confidence(confidence)
    if not isinstance(max_results, int) or isinstance(max_results, bool) or max_results < 1:
        raise TimeModelError("max_results must be an integer >= 1")
    if (
        not isinstance(max_scan_chars, int)
        or isinstance(max_scan_chars, bool)
        or max_scan_chars < 1
    ):
        raise TimeModelError("max_scan_chars must be an integer >= 1")
    if not isinstance(source, str) or not source.strip():
        raise TimeModelError("source must be non-empty")
    # Resolve timezone once so invalid names fail before scanning.
    _resolve_default_tz(default_tz)

    window = content[:max_scan_chars]
    matches: list[tuple[int, int, str]] = []
    for pattern in (_ISO_COMBINED_RE, _TWELVE_HOUR_RE, _TWENTY_FOUR_HOUR_RE):
        for match in pattern.finditer(window):
            matches.append((match.start(), match.end(), match.group(0)))

    matches.sort(key=lambda item: (item[0], -(item[1] - item[0]), item[1]))
    results: list[ExtractedTime] = []
    last_end = -1
    for start, end, raw in matches:
        if start < last_end:
            continue
        last_end = end
        raw_cleaned = raw.strip()
        if not raw_cleaned:
            continue
        try:
            value = parse_time_value(
                raw_cleaned,
                source=source,
                confidence=validated_confidence,
                reference=reference,
                default_tz=default_tz,
            )
        except TimeModelError:
            continue
        line_number = window.count("\n", 0, start) + 1
        results.append(
            ExtractedTime(
                time=value,
                locator=Locator(line=line_number),
                raw_text=raw_cleaned,
            )
        )
        if len(results) >= max_results:
            break
    return tuple(results)


# --------------------------------------------------------------------- storage


def time_set_to_storage(time_set: TimeSet) -> dict[str, Any]:
    """Serialize a :class:`TimeSet` to a JSON-safe mapping for JSONB storage."""
    if not isinstance(time_set, TimeSet):
        raise TimeModelError("time_set must be a TimeSet")
    return time_set.model_dump(mode="json")


def time_set_from_storage(payload: Mapping[str, Any]) -> TimeSet:
    """Validate and restore a :class:`TimeSet` from stored JSON-dict metadata."""
    if not isinstance(payload, Mapping):
        raise TimeModelError("time_set storage payload must be a mapping")
    try:
        return TimeSet.model_validate(dict(payload))
    except (ValidationError, TypeError, ValueError) as exc:
        raise TimeModelError(f"Invalid stored TimeSet: {exc}") from exc


def hypotheses_to_storage(
    hypotheses: Sequence[ClockOffsetHypothesis],
) -> list[dict[str, Any]]:
    """Serialize offset hypotheses to JSON-safe mappings preserving support refs."""
    serialized: list[dict[str, Any]] = []
    for hypothesis in hypotheses:
        if not isinstance(hypothesis, ClockOffsetHypothesis):
            raise TimeModelError("hypotheses must contain ClockOffsetHypothesis items")
        serialized.append(hypothesis.model_dump(mode="json"))
    return serialized


def hypotheses_from_storage(
    payload: Sequence[Mapping[str, Any]],
) -> tuple[ClockOffsetHypothesis, ...]:
    """Restore offset hypotheses from stored JSON-dict metadata."""
    if isinstance(payload, (str, bytes, Mapping)) or not isinstance(payload, Sequence):
        raise TimeModelError("hypotheses storage payload must be a sequence of mappings")
    restored: list[ClockOffsetHypothesis] = []
    for item in payload:
        if not isinstance(item, Mapping):
            raise TimeModelError("each stored hypothesis must be a mapping")
        try:
            restored.append(ClockOffsetHypothesis.model_validate(dict(item)))
        except (ValidationError, TypeError, ValueError) as exc:
            raise TimeModelError(f"Invalid stored clock offset hypothesis: {exc}") from exc
    return tuple(restored)


def time_model_to_storage(bundle: TimeModelBundle) -> dict[str, Any]:
    """Serialize a time model bundle (timestamps + hypotheses) for JSONB storage."""
    if not isinstance(bundle, TimeModelBundle):
        raise TimeModelError("bundle must be a TimeModelBundle")
    return {
        "timestamps": time_set_to_storage(bundle.timestamps),
        "offset_hypotheses": hypotheses_to_storage(bundle.offset_hypotheses),
    }


def time_model_from_storage(payload: Mapping[str, Any]) -> TimeModelBundle:
    """Restore a validated time model bundle from stored JSON-dict metadata."""
    if not isinstance(payload, Mapping):
        raise TimeModelError("time model storage payload must be a mapping")
    if "timestamps" not in payload:
        raise TimeModelError("time model storage payload requires a 'timestamps' key")
    hypotheses_payload = payload.get("offset_hypotheses", [])
    return TimeModelBundle(
        timestamps=time_set_from_storage(payload["timestamps"]),
        offset_hypotheses=hypotheses_from_storage(hypotheses_payload),
    )


# --------------------------------------------------------------- hypotheses


def create_clock_offset_hypothesis(
    *,
    evidence_id: str,
    offset_seconds: int,
    basis: str,
    support_refs: Sequence[EvidenceRef],
    confidence: float,
    asserted_by: str,
) -> ClockOffsetHypothesis:
    """Build an offset hypothesis that must carry at least one support reference.

    Positive ``offset_seconds`` means the evidence clock runs ahead of true time
    (see the module docstring for the convention).
    """
    if isinstance(offset_seconds, bool) or not isinstance(offset_seconds, int):
        raise TimeModelError("offset_seconds must be an integer")
    if not isinstance(basis, str) or not basis.strip():
        raise TimeModelError("basis must not be empty")
    if isinstance(support_refs, (str, bytes)) or not isinstance(support_refs, Sequence):
        raise TimeModelError("support_refs must be a sequence of EvidenceRef values")
    refs = tuple(support_refs)
    if not refs:
        raise TimeModelError("offset hypotheses must carry at least one support reference")
    if not all(isinstance(ref, EvidenceRef) for ref in refs):
        raise TimeModelError("support_refs must contain only EvidenceRef values")
    validated_confidence = _validate_confidence(confidence)
    try:
        return ClockOffsetHypothesis(
            evidence_id=evidence_id,
            offset_seconds=offset_seconds,
            basis=basis.strip(),
            support_refs=refs,
            confidence=validated_confidence,
            asserted_by=asserted_by,
        )
    except ValidationError as exc:
        raise TimeModelError(f"Invalid clock offset hypothesis: {exc}") from exc


def select_clock_offset_hypothesis(
    hypotheses: Sequence[ClockOffsetHypothesis],
    *,
    evidence_id: str | None = None,
    min_confidence: float = 0.0,
) -> ClockOffsetHypothesis | None:
    """Select the best supported hypothesis deterministically.

    Filters by ``evidence_id`` (when given) and ``min_confidence``; the highest
    confidence wins, with ties broken by smaller absolute offset, offset value,
    basis, and evidence id.
    """
    threshold = _validate_confidence(min_confidence)
    matching: list[ClockOffsetHypothesis] = []
    for hypothesis in hypotheses:
        if not isinstance(hypothesis, ClockOffsetHypothesis):
            raise TimeModelError("hypotheses must contain ClockOffsetHypothesis items")
        if evidence_id is not None and hypothesis.evidence_id != evidence_id:
            continue
        if hypothesis.confidence >= threshold:
            matching.append(hypothesis)
    if not matching:
        return None
    matching.sort(
        key=lambda item: (
            -item.confidence,
            abs(item.offset_seconds),
            item.offset_seconds,
            item.basis,
            item.evidence_id,
        )
    )
    return matching[0]


def provenance_for_hypothesis(
    hypothesis: ClockOffsetHypothesis,
    *,
    source_evidence_version_id: str,
    produced_by: ProvenanceProducer = ProvenanceProducer.RULE,
    tool: str | None = None,
    tool_version: str | None = None,
    model: str | None = None,
    locator: Locator | None = None,
    inputs: Sequence[str] = (),
    created_at: datetime | None = None,
) -> Provenance:
    """Build a :class:`Provenance` record for an offset hypothesis.

    The hypothesis evidence id, every support-reference evidence id, and any
    extra ``inputs`` are recorded (deduplicated, order preserving) so the
    hypothesis chain can be traced back to its sources.
    """
    if not isinstance(hypothesis, ClockOffsetHypothesis):
        raise TimeModelError("hypothesis must be a ClockOffsetHypothesis")
    input_ids: list[str] = []
    for artifact_id in (
        hypothesis.evidence_id,
        *(ref.evidence_id for ref in hypothesis.support_refs),
        *inputs,
    ):
        if artifact_id not in input_ids:
            input_ids.append(artifact_id)
    try:
        return Provenance(
            source_evidence_version_id=source_evidence_version_id,
            locator=locator,
            produced_by=ProvenanceProducer(produced_by),
            tool=tool,
            tool_version=tool_version,
            model=model,
            inputs=tuple(input_ids),
            created_at=created_at or datetime.now(UTC),
        )
    except (ValidationError, ValueError) as exc:
        raise TimeModelError(f"Invalid hypothesis provenance: {exc}") from exc


def format_clock_offset_note(hypothesis: ClockOffsetHypothesis) -> str:
    """Format a human-readable note for ``evidence_versions.clock_offset_note``."""
    if not isinstance(hypothesis, ClockOffsetHypothesis):
        raise TimeModelError("hypothesis must be a ClockOffsetHypothesis")
    if hypothesis.offset_seconds > 0:
        relation = f"ahead of true time by {hypothesis.offset_seconds}s"
    elif hypothesis.offset_seconds < 0:
        relation = f"behind true time by {abs(hypothesis.offset_seconds)}s"
    else:
        relation = "aligned with true time (0s offset)"
    support = ", ".join(ref.evidence_id for ref in hypothesis.support_refs) or "none"
    return (
        f"Clock offset hypothesis for {hypothesis.evidence_id}: {relation}; "
        f"basis: {hypothesis.basis}; support: {support}; "
        f"confidence: {hypothesis.confidence:.3f}; asserted_by: {hypothesis.asserted_by}"
    )


# ----------------------------------------------------------- corrected times


def apply_clock_offset(
    value: TimeValue,
    offset_seconds: int,
    *,
    source: str | None = None,
    confidence: float | None = None,
) -> TimeValue:
    """Return a corrected copy of ``value`` without mutating the original.

    ``offset_seconds`` is the amount the displayed clock is ahead of true time,
    so the corrected value is ``value.value - offset_seconds``. The original
    :class:`TimeValue` is left unchanged.
    """
    if not isinstance(value, TimeValue):
        raise TimeModelError("value must be a TimeValue")
    if isinstance(offset_seconds, bool) or not isinstance(offset_seconds, int):
        raise TimeModelError("offset_seconds must be an integer")
    resolved_confidence = (
        value.confidence if confidence is None else _validate_confidence(confidence)
    )
    resolved_source = source or f"{value.source}; offset_seconds={offset_seconds:+d}"
    if not isinstance(resolved_source, str) or not resolved_source.strip():
        raise TimeModelError("source must not be empty")
    corrected_datetime = value.value - timedelta(seconds=offset_seconds)
    try:
        return TimeValue(
            value=corrected_datetime,
            tz=value.tz,
            precision=value.precision,
            confidence=resolved_confidence,
            source=resolved_source,
        )
    except ValidationError as exc:
        raise TimeModelError(f"Invalid corrected time value: {exc}") from exc


def correct_time_value(
    original: TimeValue,
    hypothesis: ClockOffsetHypothesis,
    *,
    source: str | None = None,
) -> TimeCorrection:
    """Compute a corrected time from ``original`` using an offset hypothesis.

    Returns a :class:`TimeCorrection` that keeps the original value and the
    corrected value side by side. The corrected confidence is
    ``original.confidence * hypothesis.confidence``. ``original`` is never
    mutated.
    """
    if not isinstance(original, TimeValue):
        raise TimeModelError("original must be a TimeValue")
    if not isinstance(hypothesis, ClockOffsetHypothesis):
        raise TimeModelError("hypothesis must be a ClockOffsetHypothesis")
    combined_confidence = original.confidence * hypothesis.confidence
    resolved_source = source or (
        f"{original.source}; clock offset {hypothesis.offset_seconds:+d}s "
        f"({hypothesis.basis})"
    )
    corrected = apply_clock_offset(
        original,
        hypothesis.offset_seconds,
        source=resolved_source,
        confidence=combined_confidence,
    )
    return TimeCorrection(
        original=original,
        corrected=corrected,
        offset_seconds=hypothesis.offset_seconds,
        hypothesis=hypothesis,
    )


def correct_displayed_time(
    time_set: TimeSet,
    hypothesis: ClockOffsetHypothesis,
    *,
    source: str | None = None,
) -> TimeCorrection:
    """Correct a :class:`TimeSet`'s displayed time without overwriting it."""
    if not isinstance(time_set, TimeSet):
        raise TimeModelError("time_set must be a TimeSet")
    if time_set.displayed_time is None:
        raise TimeModelError("TimeSet has no displayed_time to correct")
    return correct_time_value(time_set.displayed_time, hypothesis, source=source)


def resolve_time_correction(
    time_set: TimeSet,
    hypotheses: Sequence[ClockOffsetHypothesis],
    *,
    evidence_id: str | None = None,
    min_confidence: float = 0.0,
) -> TimeCorrection | None:
    """Select the best hypothesis for a time set and return its correction.

    Returns ``None`` when the time set has no displayed time, no hypothesis
    matches the filter, or no hypothesis meets ``min_confidence``.
    """
    if not isinstance(time_set, TimeSet):
        raise TimeModelError("time_set must be a TimeSet")
    if time_set.displayed_time is None:
        return None
    selected = select_clock_offset_hypothesis(
        hypotheses,
        evidence_id=evidence_id,
        min_confidence=min_confidence,
    )
    if selected is None:
        return None
    return correct_time_value(time_set.displayed_time, selected)


def build_timeline_time_fields(
    time_set: TimeSet,
    *,
    hypotheses: Sequence[ClockOffsetHypothesis] = (),
    evidence_id: str | None = None,
    min_hypothesis_confidence: float = 0.0,
    extra_source_ref: Mapping[str, Any] | None = None,
) -> TimelineTimeFields:
    """Map a time set and hypotheses to existing ``events_timeline`` fields.

    When the time set has a displayed time and a matching hypothesis, the
    corrected time becomes ``t_original`` and the unchanged displayed time stays
    in ``t_displayed``. Otherwise the event (or displayed) time becomes
    ``t_original`` and ``t_displayed`` remains the displayed value when present.
    The serialized time-model bundle is embedded under ``source_ref["time_model"]``
    alongside any ``extra_source_ref`` entries.
    """
    if not isinstance(time_set, TimeSet):
        raise TimeModelError("time_set must be a TimeSet")
    if not isinstance(hypotheses, Sequence):
        raise TimeModelError("hypotheses must be a sequence")
    if extra_source_ref is not None:
        if not isinstance(extra_source_ref, Mapping):
            raise TimeModelError("extra_source_ref must be a mapping")
        if "time_model" in extra_source_ref:
            raise TimeModelError("extra_source_ref must not override 'time_model'")
    source_ref: dict[str, Any] = dict(extra_source_ref or {})
    bundle = TimeModelBundle(timestamps=time_set, offset_hypotheses=tuple(hypotheses))
    source_ref["time_model"] = time_model_to_storage(bundle)

    correction = resolve_time_correction(
        time_set,
        hypotheses,
        evidence_id=evidence_id,
        min_confidence=min_hypothesis_confidence,
    )
    if correction is not None:
        return TimelineTimeFields(
            t_original=correction.corrected.value,
            t_displayed=correction.original.value,
            t_confidence=correction.corrected.confidence,
            source_ref=source_ref,
        )

    base = time_set.event_time or time_set.displayed_time
    if base is None:
        raise TimeModelError(
            "TimeSet needs event_time, displayed_time, or a matching hypothesis "
            "to build timeline fields"
        )
    return TimelineTimeFields(
        t_original=base.value,
        t_displayed=time_set.displayed_time.value if time_set.displayed_time else None,
        t_confidence=base.confidence,
        source_ref=source_ref,
    )


__all__ = [
    "DEFAULT_MAX_EXTRACTED_TIMES",
    "DEFAULT_MAX_EXTRACT_SCAN_CHARS",
    "MAX_TIME_TEXT_CHARS",
    "TimeCorrection",
    "TimelineTimeFields",
    "TimeModelBundle",
    "TimeModelError",
    "apply_clock_offset",
    "build_timeline_time_fields",
    "correct_displayed_time",
    "correct_time_value",
    "create_clock_offset_hypothesis",
    "extract_times",
    "format_clock_offset_note",
    "hypotheses_from_storage",
    "hypotheses_to_storage",
    "parse_time_value",
    "provenance_for_hypothesis",
    "resolve_time_correction",
    "select_clock_offset_hypothesis",
    "time_model_from_storage",
    "time_model_to_storage",
    "time_set_from_storage",
    "time_set_to_storage",
    "try_parse_time_value",
]
