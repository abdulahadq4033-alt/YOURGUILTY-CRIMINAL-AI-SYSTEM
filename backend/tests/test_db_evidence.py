"""Tests for evidence, immutable versions, documents, chunks, and derived observations."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from yourguilty.store.db import AppBase, create_session_factory, session_scope
from yourguilty.store.models.evidence import (
    DerivedObservationRow,
    DocumentRow,
    EvidenceRow,
    EvidenceVersionRow,
    ExtractedChunkRow,
)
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


def _seed_case(session: Session) -> str:
    repo = CoreRepository(session)
    user = repo.create_user(email="ev_owner@example.com")
    case = repo.create_case(
        owner_id=user.id,
        title="CCTV Audit Case",
        jurisdiction_profile="fictional_common",
        generator_version="0.1.0",
        seed=1,
    )
    return case.id


def test_evidence_timestamps_chunks_and_observations(db_session: Session) -> None:
    """Separate recorded/document/uploaded/extracted timestamps persist distinctly."""
    case_id = _seed_case(db_session)
    recorded = datetime(2026, 12, 10, 21, 15, tzinfo=UTC)
    doc_created = datetime(2026, 12, 11, 8, 0, tzinfo=UTC)
    uploaded = datetime(2026, 12, 12, 9, 30, tzinfo=UTC)
    extracted = datetime(2026, 12, 12, 9, 31, tzinfo=UTC)

    ev = EvidenceRow(
        id="ev_cctv_01",
        case_id=case_id,
        kind="cctv_log",
        title="Lobby Camera Log",
        media_type="pdf",
        owner_principal_id="prin_detective",
        created_by="truth_engine",
    )
    db_session.add(ev)
    db_session.flush()

    evv = EvidenceVersionRow(
        id="evv_cctv_01",
        evidence_id=ev.id,
        case_id=case_id,
        sha256="a" * 64,
        file_uri="data/originals/case_1/" + ("a" * 64),
        size_bytes=2048,
        recorded_at=recorded,
        document_created_at=doc_created,
        uploaded_at=uploaded,
        clock_offset_note="CCTV clock +15m vs door log",
    )
    db_session.add(evv)
    db_session.flush()

    doc = DocumentRow(
        id="doc_01",
        evidence_version_id=evv.id,
        page_count=3,
        parse_status="parsed",
        parser_name="pypdfium2",
        parser_version="1.0",
    )
    db_session.add(doc)
    db_session.flush()

    chunk = ExtractedChunkRow(
        id="chk_01",
        document_id=doc.id,
        chunk_index=0,
        text="21:30 Lobby entrance motion detected.",
        locator={"page": 1},
        source_kind="original",
        extractor="text_layer",
        extractor_version="1.0",
        confidence=1.0,
        extracted_ts=extracted,
        label={"scope_kind": "principals", "principals": ["prin_detective"]},
    )
    obs = DerivedObservationRow(
        id="obs_01",
        evidence_version_id=evv.id,
        kind="clock_note",
        content="Displayed timestamp is 15 minutes fast.",
        locator={"page": 1},
        provenance={"produced_by": "extractor", "source_evidence_version_id": evv.id},
        label={"scope_kind": "principals", "principals": ["prin_detective"]},
        confidence=0.9,
        extracted_ts=extracted,
    )
    db_session.add_all([chunk, obs])
    db_session.flush()

    fetched_ver = db_session.get(EvidenceVersionRow, "evv_cctv_01")
    fetched_chunk = db_session.get(ExtractedChunkRow, "chk_01")
    assert fetched_ver is not None
    assert fetched_chunk is not None
    assert fetched_ver.recorded_at.replace(tzinfo=UTC) == recorded
    assert fetched_ver.document_created_at.replace(tzinfo=UTC) == doc_created
    assert fetched_ver.uploaded_at.replace(tzinfo=UTC) == uploaded
    assert fetched_chunk.extracted_ts.replace(tzinfo=UTC) == extracted


def test_evidence_version_sha256_unique_per_case(db_session: Session) -> None:
    """Duplicate (case_id, sha256) evidence version must be rejected."""
    case_id = _seed_case(db_session)
    ev1 = EvidenceRow(
        id="ev_1",
        case_id=case_id,
        kind="report",
        title="Report 1",
        media_type="pdf",
        owner_principal_id="prin_pros",
        created_by="truth_engine",
    )
    ev2 = EvidenceRow(
        id="ev_2",
        case_id=case_id,
        kind="report",
        title="Report 2",
        media_type="pdf",
        owner_principal_id="prin_pros",
        created_by="truth_engine",
    )
    db_session.add_all([ev1, ev2])
    db_session.flush()

    same_hash = "b" * 64
    db_session.add(
        EvidenceVersionRow(
            id="evv_1",
            evidence_id="ev_1",
            case_id=case_id,
            sha256=same_hash,
            file_uri="uri1",
            size_bytes=10,
            uploaded_at=datetime.now(UTC),
        )
    )
    db_session.flush()

    db_session.add(
        EvidenceVersionRow(
            id="evv_2",
            evidence_id="ev_2",
            case_id=case_id,
            sha256=same_hash,
            file_uri="uri2",
            size_bytes=10,
            uploaded_at=datetime.now(UTC),
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_evidence_version_update_rejected_after_creation(db_session: Session) -> None:
    """Updating immutable evidence_versions fields must raise an error."""
    case_id = _seed_case(db_session)
    ev = EvidenceRow(
        id="ev_imm",
        case_id=case_id,
        kind="statement",
        title="Witness Statement",
        media_type="text",
        owner_principal_id="prin_pros",
        created_by="truth_engine",
    )
    db_session.add(ev)
    db_session.flush()

    evv = EvidenceVersionRow(
        id="evv_imm",
        evidence_id=ev.id,
        case_id=case_id,
        sha256="c" * 64,
        file_uri="uri_imm",
        size_bytes=100,
        uploaded_at=datetime.now(UTC),
    )
    db_session.add(evv)
    db_session.flush()

    evv.sha256 = "d" * 64
    with pytest.raises(ValueError, match="immutable"):
        db_session.flush()
    db_session.rollback()
