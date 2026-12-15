"""Tests for ING-008 time-model parsing, storage, hypotheses, and corrections."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest
from pydantic import ValidationError
from sqlalchemy import select

from tests.support.fixtures import create_test_session, load_golden_case
from yourguilty.case_intelligence.provenance.time import (
    TimeCorrection,
    TimeModelBundle,
    TimeModelError,
    apply_clock_offset,
    build_timeline_time_fields,
    correct_displayed_time,
    correct_time_value,
    create_clock_offset_hypothesis,
    extract_times,
    format_clock_offset_note,
    hypotheses_from_storage,
    hypotheses_to_storage,
    parse_time_value,
    provenance_for_hypothesis,
    resolve_time_correction,
    select_clock_offset_hypothesis,
    time_model_from_storage,
    time_model_to_storage,
    time_set_from_storage,
    time_set_to_storage,
    try_parse_time_value,
)
from yourguilty.domain.enums import ProvenanceProducer, TimePrecision
from yourguilty.domain.models import (
    ClockOffsetHypothesis,
    EvidenceRef,
    ExtractedTime,
    Locator,
    TimeSet,
    TimeValue,
)
from yourguilty.store.models.claims import TimelineEventRow


def test_parse_iso_datetime_date_and_precision() -> None:
    """ISO forms preserve offset, timezone label, precision, confidence, and source."""
    offset_value = timezone(timedelta(hours=5, minutes=30))
    parsed = parse_time_value(
        "2026-12-10T21:30:15+05:30",
        source="cctv_overlay",
        confidence=0.97,
    )
    assert parsed.value == datetime(2026, 12, 10, 21, 30, 15, tzinfo=offset_value)
    assert parsed.tz == "+05:30"
    assert parsed.precision == TimePrecision.SECOND
    assert parsed.confidence == 0.97
    assert parsed.source == "cctv_overlay"

    minute = parse_time_value("2026-12-10T21:30Z", source="metadata")
    assert minute.value == datetime(2026, 12, 10, 21, 30, tzinfo=UTC)
    assert minute.tz == "UTC"
    assert minute.precision == TimePrecision.MINUTE

    day = parse_time_value("2026-12-10", source="header")
    assert day.value == datetime(2026, 12, 10, 0, 0)
    assert day.tz is None
    assert day.precision == TimePrecision.DAY


def test_parse_time_only_uses_reference_date_and_timezone() -> None:
    """Time-only values combine with the reference date and timezone rules."""
    value = parse_time_value("21:45", source="log", reference=date(2026, 12, 10))
    assert value.value == datetime(2026, 12, 10, 21, 45)
    assert value.precision == TimePrecision.MINUTE

    twelve = parse_time_value(
        "9:30 PM",
        source="witness_statement",
        reference=datetime(2026, 12, 10, tzinfo=UTC),
    )
    assert twelve.value == datetime(2026, 12, 10, 21, 30, tzinfo=UTC)
    assert twelve.tz == "UTC"
    assert twelve.precision == TimePrecision.MINUTE

    hour_only = parse_time_value("9 PM", source="note", reference=date(2026, 12, 10))
    assert hour_only.value == datetime(2026, 12, 10, 21, 0)
    assert hour_only.precision == TimePrecision.HOUR

    seconds = parse_time_value("21:30:05", source="log", default_tz="UTC")
    assert seconds.value == datetime(1970, 1, 1, 21, 30, 5, tzinfo=UTC)
    assert seconds.tz == "UTC"
    assert seconds.precision == TimePrecision.SECOND

    kolkata = parse_time_value("21:30", source="log", default_tz="Asia/Kolkata")
    assert kolkata.tz == "Asia/Kolkata"
    assert kolkata.value.tzinfo == ZoneInfo("Asia/Kolkata")
    assert kolkata.value.utcoffset() == timedelta(hours=5, minutes=30)

    midnight = parse_time_value("12:00 AM", source="log", reference=date(2026, 12, 10))
    assert midnight.value == datetime(2026, 12, 10, 0, 0)
    noon = parse_time_value("12:00 PM", source="log", reference=date(2026, 12, 10))
    assert noon.value == datetime(2026, 12, 10, 12, 0)


@pytest.mark.parametrize(
    "text",
    [
        "",
        "   ",
        "tomorrow",
        "2026-02-30",
        "25:00",
        "10:30 PM extra",
        "2026-12-10T21:30 PM",
    ],
)
def test_parse_rejects_unsupported_or_invalid_text(text: str) -> None:
    """Unsupported or malformed timestamps raise a TimeModelError."""
    with pytest.raises(TimeModelError):
        parse_time_value(text, source="test")
    assert try_parse_time_value(text, source="test") is None


def test_parse_validates_confidence_bounds_source_and_limits() -> None:
    """Confidence, source, type, timeout-length, and timezone inputs are validated."""
    with pytest.raises(TimeModelError):
        parse_time_value("21:30", source="test", confidence=1.1)
    with pytest.raises(TimeModelError):
        parse_time_value("21:30", source="test", confidence=True)
    with pytest.raises(TimeModelError):
        parse_time_value("21:30", source="")
    with pytest.raises(TimeModelError):
        parse_time_value(2130, source="test")  # type: ignore[arg-type]
    with pytest.raises(TimeModelError):
        parse_time_value("2" * 513, source="test")
    with pytest.raises(TimeModelError):
        parse_time_value("21:30", source="test", default_tz="Not/AZone")


def test_extract_times_returns_locators_raw_text_and_bounds() -> None:
    """Extraction handles mixed formats, line locators, ordering, and caps."""
    content = (
        "Header 2026-12-10\n"
        "Entry at 2026-12-10T21:45:00Z and 21:30.\n"
        "Backup 9:05 PM on next line.\n"
        "Ignored far tail 22:15"
    )
    extracted = extract_times(
        content,
        source="report_text",
        confidence=0.72,
        reference=date(2026, 12, 10),
    )
    assert [item.raw_text for item in extracted] == [
        "2026-12-10",
        "2026-12-10T21:45:00Z",
        "21:30",
        "9:05 PM",
        "22:15",
    ]
    assert [item.time.precision for item in extracted] == [
        TimePrecision.DAY,
        TimePrecision.SECOND,
        TimePrecision.MINUTE,
        TimePrecision.MINUTE,
        TimePrecision.MINUTE,
    ]
    assert [item.locator.line for item in extracted] == [1, 2, 2, 3, 4]
    assert all(item.time.confidence == 0.72 for item in extracted)
    assert all(item.time.source == "report_text" for item in extracted)
    assert extracted[2].time.value == datetime(2026, 12, 10, 21, 30)
    assert extracted[3].time.value == datetime(2026, 12, 10, 21, 5)

    assert len(extract_times(content, source="report_text", max_results=2)) == 2
    bounded = extract_times(
        content,
        source="report_text",
        max_scan_chars=content.index("Backup"),
    )
    assert [item.raw_text for item in bounded] == [
        "2026-12-10",
        "2026-12-10T21:45:00Z",
        "21:30",
    ]

    with pytest.raises(TimeModelError):
        extract_times(content, source="report_text", max_results=0)
    with pytest.raises(TimeModelError):
        extract_times(content, source="report_text", max_scan_chars=0)


def test_extract_times_skips_invalid_dates_without_time_only_leak() -> None:
    """An invalid combined timestamp is skipped as a unit, not re-parsed as time."""
    assert extract_times("bad 2026-13-40 21:30", source="test") == ()
    assert extract_times("ok 2026-12-10 21:30", source="test")[0].time.value == datetime(
        2026, 12, 10, 21, 30
    )


def test_time_model_storage_roundtrip_preserves_all_times_and_support_refs() -> None:
    """Strict JSON payload round trips preserve confidence, times, refs, and labels."""
    uploaded = datetime(2026, 12, 12, 9, 30, tzinfo=UTC)
    recorded = datetime(2026, 12, 10, 21, 40, tzinfo=UTC)
    created = datetime(2026, 12, 11, 8, 0, tzinfo=UTC)
    event_time = TimeValue(
        value=datetime(2026, 12, 10, 21, 30, tzinfo=UTC),
        tz="UTC",
        precision=TimePrecision.MINUTE,
        confidence=0.85,
        source="door_log",
    )
    displayed_time = TimeValue(
        value=datetime(2026, 12, 10, 21, 45, tzinfo=UTC),
        tz="UTC",
        precision=TimePrecision.MINUTE,
        confidence=0.95,
        source="cctv_overlay",
    )
    extracted = ExtractedTime(
        time=displayed_time,
        locator=Locator(frame_ts=92.5),
        raw_text="21:45",
    )
    support = EvidenceRef(
        evidence_id="ev_door_log",
        locator=Locator(page=4, line=12),
        quote="Door opened at 21:30.",
    )
    hypothesis = create_clock_offset_hypothesis(
        evidence_id="ev_cctv",
        offset_seconds=900,
        basis="matches door log entry E12",
        support_refs=(support,),
        confidence=0.9,
        asserted_by="rule",
    )
    bundle = TimeModelBundle(
        timestamps=TimeSet(
            event_time=event_time,
            document_created_at=created,
            uploaded_at=uploaded,
            recorded_at=recorded,
            displayed_time=displayed_time,
            extracted_time=(extracted,),
        ),
        offset_hypotheses=(hypothesis,),
    )

    storage = time_model_to_storage(bundle)
    restored = time_model_from_storage(json.loads(json.dumps(storage)))
    assert restored == bundle
    assert restored.timestamps.uploaded_at == uploaded
    assert restored.timestamps.recorded_at == recorded
    assert restored.timestamps.document_created_at == created
    assert restored.timestamps.displayed_time == displayed_time
    assert restored.timestamps.event_time == event_time
    assert restored.timestamps.extracted_time == (extracted,)
    assert restored.offset_hypotheses[0].support_refs == (support,)
    assert restored.offset_hypotheses[0].confidence == 0.9

    ts_payload = time_set_to_storage(bundle.timestamps)
    assert time_set_from_storage(ts_payload) == bundle.timestamps
    hyp_payload = hypotheses_to_storage(bundle.offset_hypotheses)
    assert hypotheses_from_storage(hyp_payload) == bundle.offset_hypotheses

    with pytest.raises(TimeModelError):
        time_set_from_storage({"uploaded_at": "not-a-date"})
    with pytest.raises(TimeModelError):
        time_set_from_storage("not-a-mapping")  # type: ignore[arg-type]
    with pytest.raises(TimeModelError):
        hypotheses_from_storage({"offset_seconds": 900})  # type: ignore[arg-type]
    with pytest.raises(TimeModelError):
        time_model_from_storage({})
    with pytest.raises(TimeModelError):
        time_model_from_storage({"timestamps": ts_payload, "offset_hypotheses": {}})


def test_hypothesis_factory_requires_support_refs_and_valid_fields() -> None:
    """Offset hypothesis creation preserves support references and rejects empties."""
    ref = EvidenceRef(evidence_id="ev_door_log", locator=Locator(page=4))
    hypothesis = create_clock_offset_hypothesis(
        evidence_id="ev_cctv",
        offset_seconds=900,
        basis="  matches door log entry E12  ",
        support_refs=(ref,),
        confidence=0.9,
        asserted_by="rule",
    )
    assert hypothesis.basis == "matches door log entry E12"
    assert hypothesis.support_refs == (ref,)
    assert hypothesis.asserted_by == "rule"

    with pytest.raises(TimeModelError, match="support reference"):
        create_clock_offset_hypothesis(
            evidence_id="ev_cctv",
            offset_seconds=900,
            basis="matches door log",
            support_refs=(),
            confidence=0.9,
            asserted_by="rule",
        )
    with pytest.raises(TimeModelError):
        create_clock_offset_hypothesis(
            evidence_id="ev_cctv",
            offset_seconds=True,  # type: ignore[arg-type]
            basis="bad offset",
            support_refs=(ref,),
            confidence=0.9,
            asserted_by="rule",
        )
    with pytest.raises(TimeModelError):
        create_clock_offset_hypothesis(
            evidence_id="ev_cctv",
            offset_seconds=900,
            basis="bad ref",
            support_refs=("ev_door_log",),  # type: ignore[arg-type]
            confidence=0.9,
            asserted_by="rule",
        )
    with pytest.raises(TimeModelError):
        create_clock_offset_hypothesis(
            evidence_id="ev_cctv",
            offset_seconds=900,
            basis="bad confidence",
            support_refs=(ref,),
            confidence=2.0,
            asserted_by="rule",
        )


def test_select_hypothesis_provenance_and_note() -> None:
    """Selection is deterministic; provenance lists support refs as inputs."""
    ref_a = EvidenceRef(evidence_id="ev_door_log", locator=Locator(page=4))
    low = create_clock_offset_hypothesis(
        evidence_id="ev_cctv",
        offset_seconds=900,
        basis="door log",
        support_refs=(ref_a,),
        confidence=0.6,
        asserted_by="rule",
    )
    high = create_clock_offset_hypothesis(
        evidence_id="ev_cctv",
        offset_seconds=-600,
        basis="guard clock",
        support_refs=(EvidenceRef(evidence_id="ev_guard_note"),),
        confidence=0.85,
        asserted_by="prin_detective",
    )
    other = create_clock_offset_hypothesis(
        evidence_id="ev_phone",
        offset_seconds=120,
        basis="phone sync",
        support_refs=(ref_a,),
        confidence=0.99,
        asserted_by="rule",
    )
    tie = create_clock_offset_hypothesis(
        evidence_id="ev_cctv",
        offset_seconds=120,
        basis="tie smaller offset",
        support_refs=(ref_a,),
        confidence=0.85,
        asserted_by="rule",
    )

    assert select_clock_offset_hypothesis([], evidence_id="ev_cctv") is None
    assert select_clock_offset_hypothesis([low, high, other], evidence_id="ev_cctv") == high
    assert select_clock_offset_hypothesis([low, high, other], min_confidence=0.95) == other
    assert select_clock_offset_hypothesis([high, tie], evidence_id="ev_cctv") == tie
    assert select_clock_offset_hypothesis([low, high], min_confidence=0.99) is None
    assert select_clock_offset_hypothesis([other], evidence_id="ev_missing") is None

    created = datetime(2026, 12, 15, 10, 0, tzinfo=UTC)
    provenance = provenance_for_hypothesis(
        low,
        source_evidence_version_id="evv_cctv_01",
        produced_by=ProvenanceProducer.RULE,
        tool="time-model",
        tool_version="0.1",
        locator=Locator(frame_ts=0.0),
        inputs=("ev_cctv", "ev_extra"),
        created_at=created,
    )
    assert provenance.source_evidence_version_id == "evv_cctv_01"
    assert provenance.inputs == ("ev_cctv", "ev_door_log", "ev_extra")
    assert provenance.created_at == created
    assert provenance.locator == Locator(frame_ts=0.0)
    assert provenance.tool == "time-model"

    note = format_clock_offset_note(low)
    assert "ev_cctv" in note
    assert "ahead of true time by 900s" in note
    assert "door log" in note
    assert "ev_door_log" in note
    assert "behind true time by 600s" in format_clock_offset_note(high)


def test_cctv_clock_15_minutes_ahead_preserves_displayed_time() -> None:
    """15-minute-ahead CCTV: displayed 21:45 corrects to 21:30 without overwrite."""
    uploaded = datetime(2026, 12, 12, 9, 30, tzinfo=UTC)
    recorded = datetime(2026, 12, 10, 21, 47, tzinfo=UTC)
    displayed = parse_time_value(
        "2026-12-10 21:45",
        source="cctv_overlay",
        confidence=0.98,
        default_tz="UTC",
    )
    raw_extracted = ExtractedTime(
        time=displayed,
        locator=Locator(frame_ts=92.5),
        raw_text="21:45",
    )
    time_set = TimeSet(
        uploaded_at=uploaded,
        recorded_at=recorded,
        displayed_time=displayed,
        extracted_time=(raw_extracted,),
    )
    support = EvidenceRef(
        evidence_id="ev_door_log",
        locator=Locator(page=4, line=12),
        quote="Door opened at 21:30.",
    )
    hypothesis = create_clock_offset_hypothesis(
        evidence_id="ev_cctv",
        offset_seconds=900,
        basis="matches door log entry E12",
        support_refs=(support,),
        confidence=0.9,
        asserted_by="rule",
    )

    original_displayed = time_set.displayed_time
    correction = correct_displayed_time(time_set, hypothesis)

    assert isinstance(correction, TimeCorrection)
    assert correction.original == displayed
    assert correction.displayed_time == displayed
    assert correction.original_time == displayed
    assert correction.corrected.value == datetime(2026, 12, 10, 21, 30, tzinfo=UTC)
    assert correction.corrected_time.value == datetime(2026, 12, 10, 21, 30, tzinfo=UTC)
    assert correction.corrected.tz == "UTC"
    assert correction.corrected.precision == TimePrecision.MINUTE
    assert correction.corrected.confidence == pytest.approx(0.98 * 0.9)
    assert "clock offset +900s" in correction.corrected.source
    assert "matches door log entry E12" in correction.corrected.source
    assert correction.offset_seconds == 900
    assert correction.hypothesis == hypothesis
    assert correction.support_refs == (support,)

    # The original TimeSet and its displayed/extracted times are untouched.
    assert time_set.displayed_time == original_displayed
    assert time_set.displayed_time.value == datetime(2026, 12, 10, 21, 45, tzinfo=UTC)
    assert time_set.extracted_time == (raw_extracted,)
    assert time_set.recorded_at == recorded
    assert time_set.uploaded_at == uploaded
    # A separate corrected copy does not mutate the original object either.
    corrected_copy = apply_clock_offset(displayed, 900)
    assert displayed.value == datetime(2026, 12, 10, 21, 45, tzinfo=UTC)
    assert corrected_copy.value == datetime(2026, 12, 10, 21, 30, tzinfo=UTC)

    resolved = resolve_time_correction(time_set, [hypothesis], evidence_id="ev_cctv")
    assert resolved is not None
    assert resolved.corrected.value == correction.corrected.value
    assert resolve_time_correction(time_set, [hypothesis], evidence_id="ev_other") is None
    assert resolve_time_correction(time_set, [], evidence_id="ev_cctv") is None

    # Timeline storage keeps corrected original and displayed times side by side.
    fields = build_timeline_time_fields(
        time_set,
        hypotheses=[hypothesis],
        evidence_id="ev_cctv",
        extra_source_ref={"evidence_id": "ev_cctv"},
    )
    assert fields.t_original == datetime(2026, 12, 10, 21, 30, tzinfo=UTC)
    assert fields.t_displayed == datetime(2026, 12, 10, 21, 45, tzinfo=UTC)
    assert fields.t_confidence == pytest.approx(0.98 * 0.9)
    assert fields.source_ref["evidence_id"] == "ev_cctv"
    stored_bundle = time_model_from_storage(fields.source_ref["time_model"])
    assert stored_bundle.timestamps.displayed_time == displayed
    assert stored_bundle.offset_hypotheses == (hypothesis,)
    assert stored_bundle.offset_hypotheses[0].support_refs == (support,)


def test_clock_behind_and_timeline_fallbacks() -> None:
    """Negative offsets add time; timeline fallback uses event/displayed times."""
    displayed = TimeValue(
        value=datetime(2026, 12, 10, 21, 25, tzinfo=UTC),
        tz="UTC",
        precision=TimePrecision.MINUTE,
        confidence=0.9,
        source="overlay",
    )
    event = TimeValue(
        value=datetime(2026, 12, 10, 21, 30, tzinfo=UTC),
        tz="UTC",
        precision=TimePrecision.MINUTE,
        confidence=0.8,
        source="log",
    )
    uploaded = datetime(2026, 12, 12, 9, 30, tzinfo=UTC)
    time_set = TimeSet(uploaded_at=uploaded, displayed_time=displayed)
    correction = correct_time_value(displayed, create_clock_offset_hypothesis(
        evidence_id="ev_cam",
        offset_seconds=-300,
        basis="clock behind by 5 minutes",
        support_refs=(EvidenceRef(evidence_id="ev_ref"),),
        confidence=1.0,
        asserted_by="rule",
    ))
    assert correction.corrected.value == datetime(2026, 12, 10, 21, 30, tzinfo=UTC)
    assert correction.original == displayed

    no_hypothesis = build_timeline_time_fields(time_set)
    assert no_hypothesis.t_original == displayed.value
    assert no_hypothesis.t_displayed == displayed.value
    assert no_hypothesis.t_confidence == 0.9

    event_set = TimeSet(uploaded_at=uploaded, event_time=event, displayed_time=displayed)
    with_event = build_timeline_time_fields(event_set)
    assert with_event.t_original == event.value
    assert with_event.t_displayed == displayed.value
    assert with_event.t_confidence == 0.8

    with pytest.raises(TimeModelError):
        build_timeline_time_fields(TimeSet(uploaded_at=uploaded))
    with pytest.raises(TimeModelError):
        build_timeline_time_fields(time_set, extra_source_ref={"time_model": "override"})
    with pytest.raises(TimeModelError):
        correct_displayed_time(TimeSet(uploaded_at=uploaded), correction.hypothesis)
    with pytest.raises(TimeModelError):
        apply_clock_offset(displayed, "900")  # type: ignore[arg-type]
    with pytest.raises(ValidationError):
        TimeCorrection(
            original=displayed,
            corrected=correction.corrected,
            offset_seconds=1,
            hypothesis=correction.hypothesis,
        )


def test_timeline_storage_persists_displayed_and_corrected_times() -> None:
    """Existing events_timeline columns store both times and the hypothesis chain."""
    with create_test_session() as session:
        golden = load_golden_case(session)
        displayed = TimeValue(
            value=datetime(2026, 12, 10, 21, 45, tzinfo=UTC),
            tz="UTC",
            precision=TimePrecision.MINUTE,
            confidence=0.97,
            source="cctv_overlay",
        )
        time_set = TimeSet(
            uploaded_at=datetime(2026, 12, 12, 9, 30, tzinfo=UTC),
            displayed_time=displayed,
        )
        support = EvidenceRef(
            evidence_id=golden.evidence("police_report"),
            locator=Locator(page=4),
            quote="Entry at 21:30.",
        )
        hypothesis = create_clock_offset_hypothesis(
            evidence_id=golden.evidence("scene_photo"),
            offset_seconds=900,
            basis="matches door log entry E12",
            support_refs=(support,),
            confidence=0.9,
            asserted_by="rule",
        )
        fields = build_timeline_time_fields(time_set, hypotheses=[hypothesis])
        row = TimelineEventRow(
            id="evt_cctv_2130",
            case_id=golden.case_id,
            kind="cctv_observation",
            t_original=fields.t_original,
            t_displayed=fields.t_displayed,
            t_confidence=fields.t_confidence,
            source_ref=fields.source_ref,
            label={
                "scope_kind": "principals",
                "principals": [golden.principal("prosecutor")],
            },
        )
        session.add(row)
        session.flush()
        session.expire_all()

        stored = session.scalar(
            select(TimelineEventRow).where(TimelineEventRow.id == "evt_cctv_2130")
        )
        assert stored is not None
        assert stored.t_original.replace(tzinfo=UTC) == datetime(
            2026, 12, 10, 21, 30, tzinfo=UTC
        )
        assert stored.t_displayed is not None
        assert stored.t_displayed.replace(tzinfo=UTC) == datetime(
            2026, 12, 10, 21, 45, tzinfo=UTC
        )
        assert stored.t_confidence == pytest.approx(0.97 * 0.9)
        restored = time_model_from_storage(stored.source_ref["time_model"])
        assert restored.timestamps.displayed_time == displayed
        assert restored.offset_hypotheses[0].support_refs == (support,)
        assert restored.offset_hypotheses[0].offset_seconds == 900


def test_clock_offset_hypothesis_domain_accepts_legacy_empty_refs() -> None:
    """Domain type remains compatible; the helper/factory enforces support refs."""
    legacy = ClockOffsetHypothesis(
        evidence_id="ev_cctv",
        offset_seconds=60,
        basis="unverified guess",
        confidence=0.2,
        asserted_by="rule",
    )
    assert legacy.support_refs == ()
    with pytest.raises(TimeModelError):
        create_clock_offset_hypothesis(
            evidence_id="ev_cctv",
            offset_seconds=60,
            basis="unverified guess",
            support_refs=(),
            confidence=0.2,
            asserted_by="rule",
        )
