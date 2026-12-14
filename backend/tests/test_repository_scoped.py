"""Principal-scoped repository tests: multi-principal reads, uniform denial, boundary.

The boundary test enforces DB-009 step 2: raw evidence/chunk/event ORM access is
only allowed inside ``permissions/``, the repository layer, and ingestion.
"""

from __future__ import annotations

import inspect
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session

from yourguilty.domain.enums import Role
from yourguilty.permissions import SPECTATOR_PRINCIPAL_ID, SYSTEM_PRINCIPAL_ID
from yourguilty.store.db import AppBase, create_session_factory, session_scope
from yourguilty.store.models.access import EvidenceGrantRow
from yourguilty.store.models.core import AgentRow, CaseRow, UserRow
from yourguilty.store.models.evidence import (
    DocumentRow,
    EvidenceRow,
    EvidenceVersionRow,
    ExtractedChunkRow,
)
from yourguilty.store.models.trial import TrialEventRow, TrialRow
from yourguilty.store.repositories import PrincipalScopedRepository

PACKAGE_ROOT = Path(__file__).resolve().parents[1] / "yourguilty"

# Modules allowed to touch raw evidence/chunk/event rows. Ingestion may write
# evidence; permission resolution and the scoped repository may read it.
_ALLOWED_RAW_ACCESS_PATHS = (
    "store/models/",
    "store/repositories/",
    "permissions/",
    "case_intelligence/ingest/",
)

_PROTECTED_SYMBOLS = (
    "EvidenceRow",
    "EvidenceVersionRow",
    "DocumentRow",
    "ExtractedChunkRow",
    "DerivedObservationRow",
    "TrialEventRow",
)

_PROTECTED_TABLES = (
    "evidence",
    "evidence_versions",
    "documents",
    "extracted_chunks",
    "derived_observations",
    "trial_events",
)

_RAW_SQL_RE = re.compile(
    r"\b(?:from|join|into|update)\s+(" + "|".join(_PROTECTED_TABLES) + r")\b",
    re.IGNORECASE,
)
_TEXT_CALL_RE = re.compile(r"text\((.*?)\)", re.DOTALL)


@dataclass(frozen=True)
class SeededRepositoryCase:
    """Identifiers created by the repository test fixture."""

    case_id: str
    trial_id: str
    other_case_id: str
    other_trial_id: str
    evidence: dict[str, str]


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


def _is_allowed_raw_access_path(relative_path: str) -> bool:
    """Return whether a package module may reference raw evidence/chunk/event rows."""
    return any(
        relative_path == allowed.rstrip("/") or relative_path.startswith(allowed)
        for allowed in _ALLOWED_RAW_ACCESS_PATHS
    )


def _source_violations(relative_path: str, contents: str) -> list[str]:
    """Return boundary violations for one synthetic or real source file."""
    if _is_allowed_raw_access_path(relative_path):
        return []

    violations = [
        f"protected symbol {symbol}"
        for symbol in _PROTECTED_SYMBOLS
        if re.search(rf"\b{symbol}\b", contents)
    ]
    for match in _TEXT_CALL_RE.finditer(contents):
        if _RAW_SQL_RE.search(match.group(1)):
            violations.append("raw SQL on a protected table")
            break
    return violations


def _add_agent(session: Session, case_id: str, principal_id: str, role: Role) -> None:
    session.add(
        AgentRow(
            id=f"agt_{case_id}_{principal_id}",
            case_id=case_id,
            principal_id=principal_id,
            role=role.value,
            policy_id="policy_default",
            model_profile="local-default",
        )
    )


def _add_evidence_item(
    session: Session,
    case_id: str,
    evidence_id: str,
    *,
    document_id: str,
    version_id: str,
) -> None:
    session.add(
        EvidenceRow(
            id=evidence_id,
            case_id=case_id,
            kind="witness_statement",
            title=evidence_id,
            media_type="text",
            owner_principal_id="prin_pros",
            current_version_id=version_id,
            created_by="test",
        )
    )
    session.flush()
    session.add(
        EvidenceVersionRow(
            id=version_id,
            evidence_id=evidence_id,
            case_id=case_id,
            sha256=f"sha_{version_id}",
            file_uri=f"file:///{version_id}",
            size_bytes=10,
        )
    )
    session.flush()
    session.add(
        DocumentRow(
            id=document_id,
            evidence_version_id=version_id,
            parse_status="parsed",
            parser_name="test",
            parser_version="1",
        )
    )


def _add_chunk(
    session: Session,
    chunk_id: str,
    document_id: str,
    index: int,
    *,
    scope_kind: str,
    principals: list[str],
    evidence_id: str,
) -> None:
    session.add(
        ExtractedChunkRow(
            id=chunk_id,
            document_id=document_id,
            chunk_index=index,
            text=f"text for {chunk_id}",
            locator={"page": index + 1},
            source_kind="original",
            extractor="test",
            extractor_version="1",
            extracted_ts=datetime(2026, 12, 14, 10, 0, tzinfo=UTC),
            label={
                "scope_kind": scope_kind,
                "principals": principals,
                "derived_from": [evidence_id],
            },
        )
    )


@pytest.fixture()
def seeded(db_session: Session) -> SeededRepositoryCase:
    """Seed one case with role principals, scoped evidence, chunks, and events."""
    session = db_session
    session.add(UserRow(id="usr_repo", email="repo@example.com"))
    session.flush()
    session.add(
        CaseRow(
            id="case_repo_1",
            owner_id="usr_repo",
            title="Repository Case",
            jurisdiction_profile="fictional_common",
            generator_version="0.1.0",
            seed=11,
        )
    )
    session.add(
        CaseRow(
            id="case_repo_2",
            owner_id="usr_repo",
            title="Other Repository Case",
            jurisdiction_profile="fictional_common",
            generator_version="0.1.0",
            seed=12,
        )
    )
    session.flush()
    session.add(TrialRow(id="trial_repo_1", case_id="case_repo_1"))
    session.add(TrialRow(id="trial_repo_2", case_id="case_repo_2"))
    session.flush()

    for principal_id, role in (
        ("prin_pros", Role.PROSECUTOR),
        ("prin_def", Role.DEFENSE),
        ("prin_judge", Role.JUDGE),
        ("prin_wit", Role.WITNESS),
    ):
        _add_agent(session, "case_repo_1", principal_id, role)
    _add_agent(session, "case_repo_2", "prin_other", Role.PROSECUTOR)
    session.flush()

    evidence = {
        "pros": "ev_repo_pros",
        "defense": "ev_repo_def",
        "unrelated": "ev_repo_unrelated",
    }
    _add_evidence_item(
        session,
        "case_repo_1",
        evidence["pros"],
        document_id="doc_repo_pros",
        version_id="evv_repo_pros",
    )
    _add_evidence_item(
        session,
        "case_repo_1",
        evidence["defense"],
        document_id="doc_repo_def",
        version_id="evv_repo_def",
    )
    _add_evidence_item(
        session,
        "case_repo_1",
        evidence["unrelated"],
        document_id="doc_repo_unrelated",
        version_id="evv_repo_unrelated",
    )
    session.flush()

    for evidence_id, principal_id in (
        (evidence["pros"], "prin_pros"),
        (evidence["defense"], "prin_def"),
    ):
        session.add(
            EvidenceGrantRow(
                id=f"grant_{principal_id}_{evidence_id}",
                evidence_id=evidence_id,
                principal_id=principal_id,
            )
        )
    session.flush()

    _add_chunk(
        session,
        "chk_repo_pros_public",
        "doc_repo_pros",
        0,
        scope_kind="public",
        principals=[],
        evidence_id=evidence["pros"],
    )
    _add_chunk(
        session,
        "chk_repo_pros_def_only",
        "doc_repo_pros",
        1,
        scope_kind="principals",
        principals=["prin_def"],
        evidence_id=evidence["pros"],
    )
    _add_chunk(
        session,
        "chk_repo_def_public",
        "doc_repo_def",
        0,
        scope_kind="public",
        principals=[],
        evidence_id=evidence["defense"],
    )
    _add_chunk(
        session,
        "chk_repo_unrelated_public",
        "doc_repo_unrelated",
        0,
        scope_kind="public",
        principals=[],
        evidence_id=evidence["unrelated"],
    )

    events = (
        ("evt_repo_public", 1, "public", []),
        ("evt_repo_record", 2, "record", []),
        ("evt_repo_private_pros", 3, "private", ["prin_pros"]),
        ("evt_repo_private_wit", 4, "private", ["prin_wit"]),
    )
    for event_id, seq, channel, scope in events:
        session.add(
            TrialEventRow(
                id=event_id,
                trial_id="trial_repo_1",
                seq=seq,
                type="courtroom.say",
                channel=channel,
                principal_scope=scope,
                payload={"text": event_id},
                idempotency_key=f"idem_{event_id}",
            )
        )
    session.flush()
    return SeededRepositoryCase(
        case_id="case_repo_1",
        trial_id="trial_repo_1",
        other_case_id="case_repo_2",
        other_trial_id="trial_repo_2",
        evidence=evidence,
    )


def test_every_public_read_method_requires_a_principal() -> None:
    """A principal is a mandatory first argument on every public read method."""
    expected = {
        "get_evidence",
        "list_evidence",
        "get_chunk",
        "list_chunks_for_evidence",
        "get_event",
        "list_events",
    }
    public_methods = {
        name
        for name, member in inspect.getmembers(PrincipalScopedRepository, inspect.isfunction)
        if not name.startswith("_")
    }
    assert public_methods == expected
    for name in sorted(public_methods):
        parameters = list(
            inspect.signature(getattr(PrincipalScopedRepository, name)).parameters
        )
        assert parameters[:2] == ["self", "principal"], (
            f"{name} must take principal as its first argument, got {parameters}"
        )


def test_evidence_reads_are_principal_scoped(
    db_session: Session,
    seeded: SeededRepositoryCase,
) -> None:
    """Each principal reads only granted evidence; denial and absence look identical."""
    repo = PrincipalScopedRepository(db_session)
    ev = seeded.evidence

    pros_view = repo.get_evidence("prin_pros", ev["pros"], seeded.trial_id)
    assert pros_view is not None
    assert pros_view.id == ev["pros"]
    assert pros_view.case_id == seeded.case_id

    assert repo.get_evidence("prin_def", ev["pros"], seeded.trial_id) is None
    assert repo.get_evidence("prin_pros", ev["defense"], seeded.trial_id) is None
    assert repo.get_evidence("prin_pros", "ev_repo_missing", seeded.trial_id) is None
    assert repo.get_evidence("prin_missing", ev["pros"], seeded.trial_id) is None

    assert [view.id for view in repo.list_evidence("prin_pros", seeded.trial_id)] == [
        ev["pros"]
    ]
    assert [view.id for view in repo.list_evidence("prin_def", seeded.trial_id)] == [
        ev["defense"]
    ]
    assert repo.list_evidence(SPECTATOR_PRINCIPAL_ID, seeded.trial_id) == []
    assert {
        view.id for view in repo.list_evidence(SYSTEM_PRINCIPAL_ID, seeded.trial_id)
    } == set(ev.values())

    assert repo.list_evidence("prin_missing", seeded.trial_id) == []
    assert repo.list_evidence("prin_pros", "trial_missing") == []


def test_chunk_reads_require_evidence_and_label_access(
    db_session: Session,
    seeded: SeededRepositoryCase,
) -> None:
    """Chunks are readable only through granted evidence and an allowing label."""
    repo = PrincipalScopedRepository(db_session)
    ev = seeded.evidence

    assert repo.get_chunk("prin_pros", "chk_repo_pros_public", seeded.trial_id) is not None
    assert repo.get_chunk("prin_pros", "chk_repo_pros_def_only", seeded.trial_id) is None
    assert repo.get_chunk("prin_def", "chk_repo_pros_public", seeded.trial_id) is None
    assert repo.get_chunk("prin_pros", "chk_repo_def_public", seeded.trial_id) is None
    assert (
        repo.get_chunk("prin_pros", "chk_repo_unrelated_public", seeded.trial_id) is None
    )
    assert repo.get_chunk("prin_pros", "chk_repo_missing", seeded.trial_id) is None
    assert repo.get_chunk(SPECTATOR_PRINCIPAL_ID, "chk_repo_pros_public", seeded.trial_id) is None

    pros_chunks = repo.list_chunks_for_evidence("prin_pros", ev["pros"], seeded.trial_id)
    assert [chunk.id for chunk in pros_chunks] == ["chk_repo_pros_public"]
    assert pros_chunks[0].evidence_id == ev["pros"]

    def_chunks = repo.list_chunks_for_evidence("prin_def", ev["defense"], seeded.trial_id)
    assert [chunk.id for chunk in def_chunks] == ["chk_repo_def_public"]

    assert repo.list_chunks_for_evidence("prin_pros", ev["defense"], seeded.trial_id) == []
    assert repo.list_chunks_for_evidence("prin_pros", "ev_repo_missing", seeded.trial_id) == []


def test_event_reads_use_channel_and_scope_per_principal(
    db_session: Session,
    seeded: SeededRepositoryCase,
) -> None:
    """Public, record, and private events resolve differently for each principal."""
    repo = PrincipalScopedRepository(db_session)

    assert repo.get_event("prin_wit", "evt_repo_public") is not None
    assert repo.get_event("prin_wit", "evt_repo_private_wit") is not None
    assert repo.get_event("prin_wit", "evt_repo_private_pros") is None
    assert repo.get_event("prin_wit", "evt_repo_record") is None

    assert repo.get_event("prin_judge", "evt_repo_record") is not None
    assert repo.get_event("prin_judge", "evt_repo_private_wit") is None
    assert repo.get_event("prin_pros", "evt_repo_private_pros") is not None

    assert repo.get_event(SPECTATOR_PRINCIPAL_ID, "evt_repo_public") is not None
    assert repo.get_event(SPECTATOR_PRINCIPAL_ID, "evt_repo_record") is None
    assert repo.get_event(SYSTEM_PRINCIPAL_ID, "evt_repo_record") is not None

    assert repo.get_event("prin_wit", "evt_repo_missing") is None
    assert repo.get_event("prin_missing", "evt_repo_public") is None
    assert repo.get_event("prin_other", "evt_repo_public") is None

    assert [view.id for view in repo.list_events("prin_wit", seeded.trial_id)] == [
        "evt_repo_public",
        "evt_repo_private_wit",
    ]
    assert [view.id for view in repo.list_events("prin_judge", seeded.trial_id)] == [
        "evt_repo_public",
        "evt_repo_record",
    ]
    assert [view.id for view in repo.list_events(SPECTATOR_PRINCIPAL_ID, seeded.trial_id)] == [
        "evt_repo_public"
    ]
    assert [
        view.id for view in repo.list_events("prin_wit", seeded.trial_id, after_seq=1)
    ] == ["evt_repo_private_wit"]
    assert [
        view.id for view in repo.list_events("prin_judge", seeded.trial_id, limit=1)
    ] == ["evt_repo_public"]
    assert repo.list_events("prin_missing", seeded.trial_id) == []
    assert repo.list_events("prin_pros", "trial_missing") == []

    with pytest.raises(ValueError):
        repo.list_events("prin_wit", seeded.trial_id, after_seq=-1)
    with pytest.raises(ValueError):
        repo.list_events("prin_wit", seeded.trial_id, limit=-1)


def test_principals_from_another_case_reach_nothing(
    db_session: Session,
    seeded: SeededRepositoryCase,
) -> None:
    """A principal known only in another case gets no access and no existence hints."""
    repo = PrincipalScopedRepository(db_session)
    assert repo.list_evidence("prin_other", seeded.trial_id) == []
    assert repo.get_evidence("prin_other", seeded.evidence["pros"], seeded.trial_id) is None
    assert repo.list_events("prin_other", seeded.trial_id) == []
    assert repo.get_event("prin_other", "evt_repo_public") is None


def test_raw_evidence_access_is_confined_to_authorized_layers() -> None:
    """Every package module outside permissions/repositories/ingest passes the scan."""
    violations: list[str] = []
    for source_file in PACKAGE_ROOT.rglob("*.py"):
        relative_path = source_file.relative_to(PACKAGE_ROOT).as_posix()
        contents = source_file.read_text(encoding="utf-8")
        violations.extend(
            f"{relative_path}: {violation}"
            for violation in _source_violations(relative_path, contents)
        )

    assert violations == [], (
        "Raw evidence/chunk/event access leaked outside the scoped layers: "
        f"{sorted(violations)}"
    )


def test_boundary_scanner_flags_real_raw_access() -> None:
    """The scanner detects protected ORM imports and raw SQL, and allows scoped layers."""
    leaked_import = "from yourguilty.store.models.evidence import EvidenceRow\n"
    assert _source_violations("orchestration/trial_runner.py", leaked_import)
    assert _source_violations(
        "api/public.py",
        'session.execute(text("SELECT payload FROM trial_events"))\n',
    )
    assert _source_violations(
        "case_intelligence/rag/retriever.py",
        "session.scalars(select(ExtractedChunkRow))\n",
    )
    assert not _source_violations(
        "permissions/service.py",
        "from yourguilty.store.models.evidence import EvidenceRow\n"
        'session.execute(text("SELECT id FROM evidence"))\n',
    )
    assert not _source_violations(
        "case_intelligence/ingest/parser.py",
        "from yourguilty.store.models.evidence import DocumentRow\n",
    )
