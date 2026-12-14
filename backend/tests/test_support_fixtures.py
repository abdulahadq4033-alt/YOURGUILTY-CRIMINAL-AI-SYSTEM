"""Tests for the one-call golden-case fixture loader (DB-011)."""

from __future__ import annotations

import pytest
from sqlalchemy import func, select

from tests.support.fixtures import (
    ROLE_PRINCIPALS,
    GoldenCase,
    create_case,
    create_evidence,
    create_principals,
    create_test_session,
    create_trial,
    grant_evidence,
    load_golden_case,
)
from yourguilty.permissions import SPECTATOR_PRINCIPAL_ID, PermissionService
from yourguilty.store.models.access import EvidenceGrantRow
from yourguilty.store.models.core import AgentRow, CaseRow
from yourguilty.store.models.evidence import (
    DocumentRow,
    EvidenceRow,
    EvidenceVersionRow,
    ExtractedChunkRow,
)
from yourguilty.store.models.trial import TrialRow
from yourguilty.store.repositories import PrincipalScopedRepository


def test_one_call_yields_a_case_with_principals_and_grants() -> None:
    """A single load_golden_case call produces the whole case skeleton."""
    with create_test_session() as session:
        golden = load_golden_case(session)

        assert isinstance(golden, GoldenCase)
        assert session.get(CaseRow, golden.case_id) is not None
        assert session.get(TrialRow, golden.trial_id) is not None

        assert tuple(golden.principals) == ROLE_PRINCIPALS
        assert len(set(golden.principals.values())) == len(ROLE_PRINCIPALS)
        assert set(golden.evidence_ids) == {
            "police_report",
            "witness_statement",
            "scene_photo",
        }
        assert golden.principal("prosecutor") == "prin_golden_prosecutor"
        assert golden.evidence("police_report").startswith("ev_")

        agents = session.scalars(
            select(AgentRow).where(AgentRow.case_id == golden.case_id)
        ).all()
        assert {agent.role for agent in agents} == {
            "prosecutor",
            "defense",
            "judge",
            "detective",
            "witness",
            "suspect",
            "juror",
        }
        grants = session.scalars(
            select(EvidenceGrantRow).join(
                EvidenceRow, EvidenceRow.id == EvidenceGrantRow.evidence_id
            ).where(EvidenceRow.case_id == golden.case_id)
        ).all()
        assert len(grants) == 7
        assert all(grant.revoked_at is None for grant in grants)


def test_golden_case_resolves_through_permission_service() -> None:
    """The fixture's grant distribution matches the role defaults it models."""
    with create_test_session() as session:
        golden = load_golden_case(session)
        service = PermissionService(session)
        repo = PrincipalScopedRepository(session, service)
        ev = golden.evidence_ids

        prosecutor = golden.principal("prosecutor")
        defense = golden.principal("defense")
        detective = golden.principal("detective")
        judge = golden.principal("judge")
        witness = golden.principal("witness")

        assert service.allowed_evidence_ids(prosecutor, golden.trial_id) == {
            ev["police_report"],
            ev["scene_photo"],
        }
        assert service.allowed_evidence_ids(defense, golden.trial_id) == {
            ev["witness_statement"]
        }
        assert service.allowed_evidence_ids(detective, golden.trial_id) == set(
            ev.values()
        )
        assert service.allowed_evidence_ids(judge, golden.trial_id) == set()
        assert service.allowed_evidence_ids(witness, golden.trial_id) == {
            ev["witness_statement"]
        }
        assert service.allowed_evidence_ids(SPECTATOR_PRINCIPAL_ID, golden.trial_id) == set()

        assert {view.id for view in repo.list_evidence(prosecutor, golden.trial_id)} == {
            ev["police_report"],
            ev["scene_photo"],
        }
        assert repo.get_evidence(defense, ev["police_report"], golden.trial_id) is None


def test_golden_case_evidence_starts_empty() -> None:
    """Evidence rows exist without versions, documents, or chunks."""
    with create_test_session() as session:
        golden = load_golden_case(session)
        case_evidence_ids = set(golden.evidence_ids.values())

        version_count = session.scalar(
            select(func.count())
            .select_from(EvidenceVersionRow)
            .where(EvidenceVersionRow.evidence_id.in_(case_evidence_ids))
        )
        document_count = session.scalar(select(func.count()).select_from(DocumentRow))
        chunk_count = session.scalar(select(func.count()).select_from(ExtractedChunkRow))
        assert version_count == 0
        assert document_count == 0
        assert chunk_count == 0


@pytest.mark.parametrize("attribute,key", [("principal", "bailiff"), ("evidence", "murder_weapon")])
def test_unknown_fixture_keys_raise_clear_errors(attribute: str, key: str) -> None:
    """Typos in fixture keys fail loudly instead of returning None."""
    with create_test_session() as session:
        golden = load_golden_case(session)
        with pytest.raises(KeyError, match=key):
            getattr(golden, attribute)(key)


def test_test_sessions_are_isolated_from_each_other() -> None:
    """Each create_test_session call gets a clean database."""
    with create_test_session() as first:
        load_golden_case(first)
        assert first.scalar(select(func.count()).select_from(CaseRow)) == 1

    with create_test_session() as second:
        assert second.scalar(select(func.count()).select_from(CaseRow)) == 0


def test_lower_level_factories_support_custom_shapes() -> None:
    """Factories compose without requiring the golden-case loader."""
    with create_test_session() as session:
        case_row = create_case(session, case_id="case_custom", seed=99)
        trial_row = create_trial(session, case_row.id, trial_id="trial_custom")
        principals = create_principals(session, case_row.id, prefix="prin_custom")
        evidence = create_evidence(
            session,
            case_row.id,
            evidence_id="ev_custom",
            title="Custom statement",
            owner_principal_id=principals["witness"],
        )
        grant_evidence(session, evidence.id, principals["defense"])

        service = PermissionService(session)
        assert service.allowed_evidence_ids(
            principals["defense"], trial_row.id
        ) == {"ev_custom"}
        assert service.allowed_evidence_ids(principals["prosecutor"], trial_row.id) == set()


def test_loader_is_repeatable_within_one_session() -> None:
    """Two golden cases can coexist in one session without id collisions."""
    with create_test_session() as session:
        first = load_golden_case(session)
        second = load_golden_case(session)
        assert first.case_id != second.case_id
        assert first.trial_id != second.trial_id
        assert session.scalar(select(func.count()).select_from(CaseRow)) == 2
        assert session.scalar(select(func.count()).select_from(AgentRow)) == 14
