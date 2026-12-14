"""Constraint and lifecycle tests for grants, disclosures, submissions, and admissibility."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from sqlalchemy import create_engine, event, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from yourguilty.store.db import AppBase, create_session_factory, session_scope
from yourguilty.store.models.access import (
    AdmissibilityDecisionRow,
    DisclosureEventRow,
    EvidenceGrantRow,
    EvidenceSubmissionRow,
)
from yourguilty.store.models.evidence import EvidenceRow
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


def _seed_evidence(session: Session) -> str:
    repo = CoreRepository(session)
    user = repo.create_user(email="acl_owner@example.com")
    case = repo.create_case(
        owner_id=user.id,
        title="ACL Test Case",
        jurisdiction_profile="fictional_common",
        generator_version="0.1.0",
        seed=5,
    )
    ev = EvidenceRow(
        id="ev_acl_01",
        case_id=case.id,
        kind="forensic_report",
        title="Lab Report",
        media_type="pdf",
        owner_principal_id="prin_prosecutor",
        created_by="truth_engine",
    )
    session.add(ev)
    session.flush()
    return ev.id


def test_grant_revocation_preserves_history_and_blocks_duplicate_active_grant(
    db_session: Session,
) -> None:
    """Only one active grant per (evidence, principal) is allowed; revoked rows stay."""
    ev_id = _seed_evidence(db_session)

    grant1 = EvidenceGrantRow(
        id="grt_1",
        evidence_id=ev_id,
        principal_id="prin_defense",
        granted_by_event_id="evt_10",
    )
    db_session.add(grant1)
    db_session.flush()

    # Duplicate active grant rejected (inside savepoint so outer session stays valid)
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                EvidenceGrantRow(
                    id="grt_dup",
                    evidence_id=ev_id,
                    principal_id="prin_defense",
                    granted_by_event_id="evt_11",
                )
            )
            db_session.flush()

    # Revoke grant1, then re-grant while keeping full history
    grant1.revoked_at = datetime.now(UTC)
    grant1.revoked_by_event_id = "evt_12"
    db_session.flush()

    grant2 = EvidenceGrantRow(
        id="grt_2",
        evidence_id=ev_id,
        principal_id="prin_defense",
        granted_by_event_id="evt_15",
    )
    db_session.add(grant2)
    db_session.flush()

    history = list(
        db_session.scalars(
            select(EvidenceGrantRow)
            .where(
                EvidenceGrantRow.evidence_id == ev_id,
                EvidenceGrantRow.principal_id == "prin_defense",
            )
            .order_by(EvidenceGrantRow.id)
        )
    )
    assert [g.id for g in history] == ["grt_1", "grt_2"]
    assert history[0].revoked_at is not None
    assert history[1].revoked_at is None


def test_admission_status_is_independent_from_visibility_grants(
    db_session: Session,
) -> None:
    """Evidence may be submitted/excluded or admitted independently of grants (ADR-010)."""
    ev_id = _seed_evidence(db_session)

    # Disclosed to defense before admission decision
    disclosure = DisclosureEventRow(
        id="dsc_1",
        evidence_id=ev_id,
        to_principal_id="prin_defense",
        reason="Pre-trial discovery",
    )
    submission = EvidenceSubmissionRow(
        id="sub_1",
        evidence_id=ev_id,
        submitted_by="prin_prosecutor",
        trial_id="trial_1",
        status="under_review",
    )
    db_session.add_all([disclosure, submission])
    db_session.flush()

    decision = AdmissibilityDecisionRow(
        id="adm_1",
        submission_id=submission.id,
        decision="excluded",
        ruling_id="rul_1",
        reasoning_ref="Lacks chain-of-custody foundation",
    )
    db_session.add(decision)
    db_session.flush()

    active_grants = list(
        db_session.scalars(
            select(EvidenceGrantRow).where(EvidenceGrantRow.evidence_id == ev_id)
        )
    )
    assert active_grants == []
    assert db_session.get(AdmissibilityDecisionRow, "adm_1") is not None
