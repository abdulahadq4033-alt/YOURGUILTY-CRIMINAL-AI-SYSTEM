"""TruthRepository persistence, sealing, and INV-03 isolation tests (TRU-002)."""

from __future__ import annotations

import ast
import os
import uuid
from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import sessionmaker

from yourguilty.core.config import assert_no_truth_env
from yourguilty.domain.enums import Vote
from yourguilty.store.db import TruthBase, normalize_psycopg_url
from yourguilty.truth.schemas import (
    BeliefRecord,
    EvidenceOrigin,
    Place,
    PlantedContradiction,
    PresenceInterval,
    PublicationLogEntry,
    TravelEdge,
    TrueEvent,
    TruthCharacterProfile,
    TruthPackage,
    TruthRef,
)
from yourguilty.truth.store import (
    SealedTruthError,
    TruthNotFoundError,
    TruthPackageConflictError,
    TruthRepository,
)

NOW = datetime(2026, 12, 21, 12, 0, tzinfo=UTC)
LATER = datetime(2026, 12, 21, 12, 30, tzinfo=UTC)
SHA = "b" * 64

PACKAGE_ROOT = Path(__file__).resolve().parents[1] / "yourguilty"
_FORBIDDEN_TRUTH_IMPORTERS = (
    "agents",
    "harness",
    "governance",
    "case_intelligence",
    "orchestration",
)


def _sqlite_truth_engine() -> Engine:
    engine = create_engine("sqlite:///:memory:", future=True)

    @event.listens_for(engine, "connect")
    def _attach_truth_schema(dbapi_conn, _record) -> None:
        dbapi_conn.execute("ATTACH DATABASE ':memory:' AS truth")

    TruthBase.metadata.create_all(engine)
    return engine


def _sample_package(
    *,
    pkg_id: str = "tpkg_001",
    case_id: str = "case_001",
    event_id: str = "te_1",
    belief_id: str = "bel_1",
    pc_id: str = "pc_1",
    evidence_id: str = "ev_1",
) -> TruthPackage:
    return TruthPackage(
        truth_package_id=pkg_id,
        case_id=case_id,
        seed=7,
        generator_version="hand-authored-1.0",
        culprit_character_id="char_suspect",
        verdict_truth=Vote.GUILTY,
        summary="Hidden ground truth summary.",
        places=(
            Place(place_id="pl_gate", name="Rear Gate", connected_to=("pl_lobby",)),
            Place(place_id="pl_lobby", name="Lobby", connected_to=("pl_gate",)),
        ),
        travel_matrix=(
            TravelEdge(from_place_id="pl_gate", to_place_id="pl_lobby", min_travel_seconds=60),
        ),
        characters=(
            TruthCharacterProfile(
                character_id="char_suspect",
                name="Rohan",
                role="suspect",
                background="Night guard",
                motive="Cover missing key",
                involvement_level="culprit",
                presence=(
                    PresenceInterval(
                        character_id="char_suspect",
                        place_id="pl_gate",
                        t_start=NOW,
                        t_end=LATER,
                    ),
                ),
                lie_targets=("key_location",),
            ),
        ),
        true_events=(
            TrueEvent(
                event_id=event_id,
                t_start=NOW,
                t_end=LATER,
                place_id="pl_gate",
                actors=("char_suspect",),
                action="Unlocked rear gate.",
                objects=("key_ring",),
                visible_to_witnesses=("char_w1",),
            ),
        ),
        belief_records=(
            BeliefRecord(
                belief_id=belief_id,
                holder_character_id="char_suspect",
                about_event_ids=(event_id,),
                content="Claims gate remained locked.",
                source="saw",
                confidence="certain",
                relation_to_truth="fabricated",
                motive="Conceal entry",
                distortion_note="Direct inversion of true event.",
            ),
        ),
        evidence_origins=(
            EvidenceOrigin(
                evidence_id=evidence_id,
                origin_event_ids=(event_id,),
                what_it_truly_shows="Figure unlocking rear gate.",
                authenticity="authentic",
                reliability=0.92,
                notes="Clock accurate within 5s.",
            ),
        ),
        planted_contradictions=(
            PlantedContradiction(
                pc_id=pc_id,
                a_ref=TruthRef(kind="belief", ref_id=belief_id),
                b_ref=TruthRef(kind="evidence", ref_id=evidence_id),
                explanation="Belief conflicts with CCTV.",
                resolvable_by=(TruthRef(kind="evidence", ref_id=evidence_id),),
            ),
        ),
    )


def test_truth_repository_round_trips_losslessly() -> None:
    engine = _sqlite_truth_engine()
    try:
        repo = TruthRepository.from_engine(engine)
        pkg = _sample_package()

        saved_id = repo.save_truth_package(pkg)
        assert saved_id == pkg.truth_package_id

        loaded = repo.get_truth_package(pkg.case_id)
        assert loaded is not None
        assert loaded == pkg
        assert repo.get_truth_package_by_id(pkg.truth_package_id) is not None
        assert repo.get_truth_package("missing_case") is None
    finally:
        engine.dispose()


def test_truth_repository_seal_and_conflict_guards() -> None:
    engine = _sqlite_truth_engine()
    try:
        repo = TruthRepository.from_engine(engine)
        pkg = _sample_package()
        repo.save_truth_package(pkg)

        with pytest.raises(TruthPackageConflictError):
            repo.save_truth_package(pkg)

        with pytest.raises(TruthNotFoundError):
            repo.seal_truth_package("missing_pkg", NOW)

        with pytest.raises(ValueError, match="timezone-aware"):
            repo.seal_truth_package(pkg.truth_package_id, datetime(2026, 12, 21, 12, 0))

        sealed = repo.seal_truth_package(pkg.truth_package_id, LATER)
        assert sealed.sealed_at is not None

        with pytest.raises(SealedTruthError):
            repo.seal_truth_package(pkg.truth_package_id, LATER)

        with pytest.raises(SealedTruthError):
            repo.save_truth_package(pkg)
    finally:
        engine.dispose()


def test_truth_repository_publication_log_and_cross_package_evidence_id() -> None:
    engine = _sqlite_truth_engine()
    try:
        repo = TruthRepository.from_engine(engine)
        pkg1 = _sample_package(
            pkg_id="tpkg_1", case_id="case_1", event_id="te_1", belief_id="bel_1", pc_id="pc_1"
        )
        pkg2 = _sample_package(
            pkg_id="tpkg_2", case_id="case_2", event_id="te_2", belief_id="bel_2", pc_id="pc_2"
        )
        repo.save_truth_package(pkg1)
        repo.save_truth_package(pkg2)  # Shares evidence_id="ev_1" without PK collision.

        entry = PublicationLogEntry(
            publication_id="pub_1",
            truth_package_id=pkg1.truth_package_id,
            bundle_sha256=SHA,
            published_items={"evidence": ["ev_1"], "knowledge_sheets": ["ks_1"]},
            published_at=NOW,
        )
        repo.record_publication(entry)
        with pytest.raises(TruthPackageConflictError):
            repo.record_publication(entry)
        with pytest.raises(TruthNotFoundError):
            repo.record_publication(
                entry.model_copy(
                    update={"publication_id": "pub_bad", "truth_package_id": "missing"}
                )
            )

        listed = repo.list_publications(pkg1.truth_package_id)
        assert len(listed) == 1
        assert listed[0].publication_id == "pub_1"
        assert listed[0].bundle_sha256 == SHA
    finally:
        engine.dispose()


def test_truth_repository_rejects_non_truth_postgres_role() -> None:
    engine = create_engine("postgresql+psycopg://app:secret@127.0.0.1:5434/yourguilty")
    try:
        with pytest.raises(PermissionError, match="truth_rw"):
            TruthRepository.from_engine(engine)
    finally:
        engine.dispose()


def test_assert_no_truth_env_blocks_secret_without_leaking_value() -> None:
    assert_no_truth_env({"DATABASE_URL": "postgresql://app:pw@localhost/db"})
    sentinel = "super_secret_truth_password_123"
    with pytest.raises(RuntimeError, match="TRUTH_DATABASE_URL") as exc_info:
        assert_no_truth_env({"TRUTH_DATABASE_URL": sentinel})
    assert sentinel not in str(exc_info.value)

    # Case-insensitive check (important on Windows).
    with pytest.raises(RuntimeError, match="TRUTH_DATABASE_URL"):
        assert_no_truth_env({"truth_database_url": ""})


def test_runtime_packages_never_import_truth() -> None:
    violations: list[str] = []
    for pkg_name in _FORBIDDEN_TRUTH_IMPORTERS:
        pkg_dir = PACKAGE_ROOT / pkg_name
        if not pkg_dir.exists():
            continue
        for py_file in pkg_dir.rglob("*.py"):
            tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        if alias.name == "yourguilty.truth" or alias.name.startswith(
                            "yourguilty.truth."
                        ):
                            violations.append(
                                f"{py_file.relative_to(PACKAGE_ROOT)}:{alias.name}"
                            )
                elif isinstance(node, ast.ImportFrom) and node.module:
                    if node.module == "yourguilty.truth" or node.module.startswith(
                        "yourguilty.truth."
                    ):
                        violations.append(f"{py_file.relative_to(PACKAGE_ROOT)}:{node.module}")
    assert violations == [], f"Forbidden truth imports detected: {violations}"


@pytest.mark.skipif(
    not os.environ.get("RUN_POSTGRES_PRIVILEGE_TESTS"),
    reason="Set RUN_POSTGRES_PRIVILEGE_TESTS=1 to run live Postgres TruthRepository test",
)
def test_live_postgres_truth_repository_round_trip_with_rollback() -> None:
    truth_engine = create_engine(normalize_psycopg_url(os.environ["TRUTH_DATABASE_URL"]))
    suffix = uuid.uuid4().hex[:12]
    pkg = _sample_package(
        pkg_id=f"tpkg_{suffix}",
        case_id=f"case_{suffix}",
        event_id=f"te_{suffix}",
        belief_id=f"bel_{suffix}",
        pc_id=f"pc_{suffix}",
        evidence_id=f"ev_{suffix}",
    )
    try:
        with truth_engine.connect() as conn:
            tx = conn.begin()
            try:
                session_factory = sessionmaker(bind=conn, expire_on_commit=False)
                # Use a savepoint so repository.commit() stays inside the rolled-back tx.
                repo = TruthRepository(
                    lambda: session_factory(join_transaction_mode="create_savepoint")
                )
                repo.save_truth_package(pkg)
                loaded = repo.get_truth_package(pkg.case_id)
                assert loaded == pkg
                sealed = repo.seal_truth_package(pkg.truth_package_id, LATER)
                assert sealed.sealed_at == LATER
            finally:
                tx.rollback()
    finally:
        truth_engine.dispose()
