"""Constraint tests for the claim ledger and observed timeline tables."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from pydantic import ValidationError
from sqlalchemy import create_engine, event, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from yourguilty.store.db import AppBase, create_session_factory, session_scope
from yourguilty.store.models.claims import ClaimEvidenceRow, ClaimRow, TimelineEventRow
from yourguilty.store.models.evidence import EvidenceRow
from yourguilty.store.models.trial import TrialEventRow, TrialRow
from yourguilty.store.repositories.core import CoreRepository


@pytest.fixture()
def db_session() -> Session:
    """Provide an in-memory SQLite session with foreign keys enabled."""
    engine = create_engine("sqlite+pysqlite:///:memory:")

    @event.listens_for(engine, "connect")
    def _enable_fk(dbapi_conn, _record) -> None:
        dbapi_conn.execute("PRAGMA foreign_keys=ON")

    AppBase.metadata.create_all(engine)
    factory = create_session_factory(engine)
    with session_scope(factory) as session:
        yield session
    engine.dispose()


def _seed_case_and_trial(session: Session) -> tuple[str, str]:
    repo = CoreRepository(session)
    user = repo.create_user(email="claims_owner@example.com")
    case = repo.create_case(
        owner_id=user.id,
        title="Claim Ledger Case",
        jurisdiction_profile="fictional_common",
        generator_version="0.1.0",
        seed=17,
    )
    trial = TrialRow(id="trial_claims_1", case_id=case.id)
    session.add(trial)
    session.flush()
    return case.id, trial.id


def _seed_event(session: Session, trial_id: str) -> str:
    event = TrialEventRow(
        id="evt_claim_source_1",
        trial_id=trial_id,
        seq=1,
        type="courtroom.say",
        channel="record",
        principal_scope=["all"],
        payload={"text": "I saw the defendant near the dock at 21:00."},
        idempotency_key="idem_claim_source_1",
    )
    session.add(event)
    session.flush()
    return event.id


def _label(evidence_id: str) -> dict[str, object]:
    return {
        "scope_kind": "record",
        "principals": [],
        "derived_from": [evidence_id],
    }


def _seed_evidence(session: Session, case_id: str) -> str:
    evidence = EvidenceRow(
        id="ev_claim_01",
        case_id=case_id,
        kind="witness_statement",
        title="Witness Statement",
        media_type="text",
        owner_principal_id="prin_prosecutor",
        created_by="test",
    )
    session.add(evidence)
    session.flush()
    return evidence.id


def _make_claim(
    *,
    case_id: str,
    trial_id: str,
    source_event_id: str,
    label: dict[str, object],
) -> ClaimRow:
    return ClaimRow(
        id="clm_1",
        case_id=case_id,
        trial_id=trial_id,
        speaker_principal_id="prin_witness_a",
        text="The defendant was near the dock at 21:00.",
        structured={"subject": "defendant", "predicate": "was_near", "object": "dock"},
        source_event_id=source_event_id,
        label=label,
        status="asserted",
    )


def test_claim_requires_source_event_and_valid_label(db_session: Session) -> None:
    """Claims cannot be persisted without a source event or a valid visibility label."""
    case_id, trial_id = _seed_case_and_trial(db_session)
    source_event_id = _seed_event(db_session, trial_id)
    evidence_id = _seed_evidence(db_session, case_id)

    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                _make_claim(
                    case_id=case_id,
                    trial_id=trial_id,
                    source_event_id=None,  # type: ignore[arg-type]
                    label=_label(evidence_id),
                )
            )
            db_session.flush()

    with pytest.raises(ValidationError):
        _make_claim(
            case_id=case_id,
            trial_id=trial_id,
            source_event_id=source_event_id,
            label={"scope_kind": "record", "principals": ["prin_defense"]},  # type: ignore[dict-item]
        )

    claim = _make_claim(
        case_id=case_id,
        trial_id=trial_id,
        source_event_id=source_event_id,
        label=_label(evidence_id),
    )
    db_session.add(claim)
    db_session.flush()

    stored = db_session.get(ClaimRow, claim.id)
    assert stored is not None
    assert stored.label["scope_kind"] == "record"
    assert stored.label["derived_from"] == [evidence_id]
    assert stored.status == "asserted"


def test_claim_evidence_relation_enum_is_enforced(db_session: Session) -> None:
    """claim_evidence.relation only accepts supports/contradicts/context."""
    case_id, trial_id = _seed_case_and_trial(db_session)
    source_event_id = _seed_event(db_session, trial_id)
    evidence_id = _seed_evidence(db_session, case_id)
    claim = _make_claim(
        case_id=case_id,
        trial_id=trial_id,
        source_event_id=source_event_id,
        label=_label(evidence_id),
    )
    db_session.add(claim)
    db_session.flush()

    link = ClaimEvidenceRow(
        id="clmev_1",
        claim_id=claim.id,
        evidence_id=evidence_id,
        locator={"page": 1},
        relation="supports",
        assessed_by="rule",
        confidence=0.75,
    )
    db_session.add(link)
    db_session.flush()

    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                ClaimEvidenceRow(
                    id="clmev_bad",
                    claim_id=claim.id,
                    evidence_id=evidence_id,
                    locator={"page": 2},
                    relation="refutes",
                    assessed_by="rule",
                )
            )
            db_session.flush()

    links = list(
        db_session.scalars(
            select(ClaimEvidenceRow).where(ClaimEvidenceRow.claim_id == claim.id)
        )
    )
    assert [row.relation for row in links] == ["supports"]


def test_claim_evidence_is_unique_per_relation_and_cascades_with_claim(
    db_session: Session,
) -> None:
    """Duplicate claim/evidence/relation triples fail; deleting the claim removes links."""
    case_id, trial_id = _seed_case_and_trial(db_session)
    source_event_id = _seed_event(db_session, trial_id)
    evidence_id = _seed_evidence(db_session, case_id)
    claim = _make_claim(
        case_id=case_id,
        trial_id=trial_id,
        source_event_id=source_event_id,
        label=_label(evidence_id),
    )
    db_session.add(claim)
    db_session.flush()
    db_session.add(
        ClaimEvidenceRow(
            id="clmev_a",
            claim_id=claim.id,
            evidence_id=evidence_id,
            locator={"page": 1},
            relation="context",
            assessed_by="llm",
        )
    )
    db_session.flush()

    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                ClaimEvidenceRow(
                    id="clmev_b",
                    claim_id=claim.id,
                    evidence_id=evidence_id,
                    locator={"page": 3},
                    relation="context",
                    assessed_by="rule",
                )
            )
            db_session.flush()

    db_session.delete(claim)
    db_session.flush()
    remaining = list(db_session.scalars(select(ClaimEvidenceRow)))
    assert remaining == []


def test_timeline_requires_non_empty_source_ref_and_label(db_session: Session) -> None:
    """Observed timeline entries must carry provenance and a visibility label."""
    case_id, _trial_id = _seed_case_and_trial(db_session)

    with pytest.raises(ValueError, match="source_ref"):
        TimelineEventRow(
            id="evt_tl_bad_source",
            case_id=case_id,
            kind="observed",
            t_original=datetime(2026, 12, 14, 20, 0, tzinfo=UTC),
            source_ref={},
            label={"scope_kind": "public", "principals": [], "derived_from": []},
        )

    with pytest.raises(ValidationError):
        TimelineEventRow(
            id="evt_tl_bad_label",
            case_id=case_id,
            kind="observed",
            t_original=datetime(2026, 12, 14, 20, 0, tzinfo=UTC),
            source_ref={"type": "evidence", "id": "ev_claim_01"},
            label={"scope_kind": "record", "principals": ["prin_defense"]},
        )

    row = TimelineEventRow(
        id="evt_tl_1",
        case_id=case_id,
        kind="observed",
        t_original=datetime(2026, 12, 14, 20, 0, tzinfo=UTC),
        t_displayed=datetime(2026, 12, 14, 20, 5, tzinfo=UTC),
        t_confidence=0.8,
        source_ref={"type": "evidence", "id": "ev_claim_01", "locator": {"page": 4}},
        label={"scope_kind": "public", "principals": [], "derived_from": ["ev_claim_01"]},
    )
    db_session.add(row)
    db_session.flush()

    assert db_session.get(TimelineEventRow, row.id) is not None
