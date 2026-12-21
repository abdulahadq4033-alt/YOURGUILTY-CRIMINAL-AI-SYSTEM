"""Gate G2: end-to-end golden case validation, publication, and canary scan (TRU-007)."""

from __future__ import annotations

import ast
import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy import create_engine, event, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from yourguilty.core.config import assert_no_truth_env
from yourguilty.domain.enums import Role
from yourguilty.permissions.service import PermissionService
from yourguilty.store.db import AppBase, TruthBase
from yourguilty.store.models.core import AgentRow, CaseCharacterRow, CaseRow, UserRow
from yourguilty.store.models.evidence import EvidenceRow
from yourguilty.store.models.trial import TrialRow
from yourguilty.truth.publish import publish_case_bundle, verify_no_hidden_fields
from yourguilty.truth.schemas import HIDDEN_ONLY_FIELD_NAMES, CaseBundle, TruthPackage
from yourguilty.truth.store import SealedTruthError, TruthRepository
from yourguilty.truth.validators import assert_truth_package_valid

REPO_ROOT = Path(__file__).resolve().parents[3]
GOLDEN_DIR = REPO_ROOT / "cases" / "golden_001"
PACKAGE_ROOT = REPO_ROOT / "backend" / "yourguilty"
PUBLISHED_AT = datetime(2025, 11, 14, 22, 5, tzinfo=UTC)

_FORBIDDEN_IMPORTERS = (
    "agents",
    "harness",
    "governance",
    "case_intelligence",
    "orchestration",
)


def _make_engines() -> tuple[Engine, Engine]:
    app_engine = create_engine("sqlite:///:memory:", future=True)
    AppBase.metadata.create_all(app_engine)

    truth_engine = create_engine("sqlite:///:memory:", future=True)

    @event.listens_for(truth_engine, "connect")
    def _attach_truth(dbapi_conn, _record) -> None:
        dbapi_conn.execute("ATTACH DATABASE ':memory:' AS truth")

    TruthBase.metadata.create_all(truth_engine)
    return app_engine, truth_engine


def _collect_truth_canaries(pkg: TruthPackage) -> list[str]:
    canaries = [pkg.summary]
    for pc in pkg.planted_contradictions:
        canaries.append(pc.explanation)
    for origin in pkg.evidence_origins:
        canaries.append(origin.what_it_truly_shows)
    for belief in pkg.belief_records:
        if belief.motive:
            canaries.append(belief.motive)
        if belief.distortion_note:
            canaries.append(belief.distortion_note)
    for char in pkg.characters:
        if char.motive:
            canaries.append(char.motive)
    return [text.strip() for text in canaries if len(text.strip()) >= 16]


def test_gate_g2_golden_case_validates_publishes_and_has_zero_leaks() -> None:
    truth_pkg = TruthPackage.model_validate_json(
        (GOLDEN_DIR / "truth" / "truth_package.json").read_text(encoding="utf-8")
    )
    bundle = CaseBundle.model_validate_json(
        (GOLDEN_DIR / "bundle" / "case_bundle.json").read_text(encoding="utf-8")
    )
    eval_labels = json.loads(
        (GOLDEN_DIR / "labels" / "eval_labels.json").read_text(encoding="utf-8")
    )

    # 1. Deterministic validator gate passes with zero errors.
    report = assert_truth_package_valid(truth_pkg)
    assert report.is_valid
    assert report.errors == ()

    # 2. Eval labels resolve cleanly against truth & bundle IDs.
    ev_ids = {item.evidence_id for item in bundle.evidence}
    pc_ids = {pc.pc_id for pc in truth_pkg.planted_contradictions}
    te_ids = {ev.event_id for ev in truth_pkg.true_events}
    char_ids = {char.character_id for char in truth_pkg.characters}

    assert eval_labels["case_id"] == bundle.case_id == truth_pkg.case_id
    assert eval_labels["verdict_truth"] == truth_pkg.verdict_truth.value
    assert eval_labels["culprit_character_id"] == truth_pkg.culprit_character_id
    assert set(eval_labels["planted_contradiction_ids"]) == pc_ids
    assert set(eval_labels["key_evidence_ids"]) <= ev_ids
    assert eval_labels["misleading_timestamp_evidence_id"] in ev_ids
    for char_id, allowed_events in eval_labels["knowledge_boundaries"].items():
        assert char_id in char_ids
        assert set(allowed_events) <= te_ids

    # 3. Persist TruthPackage (unsealed copy to test seal transition) into isolated truth DB.
    app_engine, truth_engine = _make_engines()
    try:
        truth_repo = TruthRepository.from_engine(truth_engine)
        unsealed = truth_pkg.model_copy(update={"sealed_at": None})
        truth_repo.save_truth_package(unsealed)
        loaded = truth_repo.get_truth_package(truth_pkg.case_id)
        assert loaded is not None
        assert loaded.truth_package_id == unsealed.truth_package_id
        assert loaded.case_id == unsealed.case_id
        assert loaded.places == unsealed.places
        assert loaded.travel_matrix == unsealed.travel_matrix
        assert loaded.characters == unsealed.characters
        assert loaded.true_events == unsealed.true_events
        assert sorted(loaded.belief_records, key=lambda b: b.belief_id) == sorted(
            unsealed.belief_records, key=lambda b: b.belief_id
        )
        assert sorted(loaded.evidence_origins, key=lambda e: e.evidence_id) == sorted(
            unsealed.evidence_origins, key=lambda e: e.evidence_id
        )
        assert sorted(loaded.planted_contradictions, key=lambda p: p.pc_id) == sorted(
            unsealed.planted_contradictions, key=lambda p: p.pc_id
        )

        # 4. Publish bundle into app DB and audit publication log.
        with Session(app_engine) as app_session:
            app_session.add(UserRow(id="user_golden_owner", email="golden@example.com"))
            app_session.commit()

            published = publish_case_bundle(
                bundle,
                app_session=app_session,
                truth_repo=truth_repo,
                owner_id="user_golden_owner",
                published_at=PUBLISHED_AT,
                truth_package=unsealed,
            )
            assert published.case_id == "case_golden_001"
            assert len(published.evidence_ids) == 10
            assert published.grant_count == 12  # 6 pros + 4 def + 2 judge

            # 5. Verify principal isolation via PermissionService.
            app_session.add_all(
                [
                    AgentRow(
                        id="ag_pros",
                        case_id=bundle.case_id,
                        principal_id="prin_pros",
                        role=Role.PROSECUTOR.value,
                        policy_id="pol_pros",
                        model_profile="default",
                    ),
                    AgentRow(
                        id="ag_def",
                        case_id=bundle.case_id,
                        principal_id="prin_def",
                        role=Role.DEFENSE.value,
                        policy_id="pol_def",
                        model_profile="default",
                    ),
                    AgentRow(
                        id="ag_judge",
                        case_id=bundle.case_id,
                        principal_id="prin_judge",
                        role=Role.JUDGE.value,
                        policy_id="pol_judge",
                        model_profile="default",
                    ),
                    TrialRow(
                        id="trial_golden",
                        case_id=bundle.case_id,
                        current_phase="OPENING_STATEMENTS",
                        state_version=1,
                    ),
                ]
            )
            app_session.commit()

            perms = PermissionService(app_session)
            grants = bundle.initial_distribution.grants_by_principal
            assert perms.allowed_evidence_ids("prin_pros", "trial_golden") == set(
                grants["prin_pros"]
            )
            assert perms.allowed_evidence_ids("prin_def", "trial_golden") == set(
                grants["prin_def"]
            )
            assert perms.allowed_evidence_ids("prin_judge", "trial_golden") == set(
                grants["prin_judge"]
            )
            assert not perms.can_read_evidence("prin_def", "ev_03_keycard_log", "trial_golden")
            assert not perms.can_read_evidence("prin_pros", "ev_06_stmt_arjun", "trial_golden")

            # 6. Canary scan across EVERY published DB row and returned artifact.
            canaries = _collect_truth_canaries(truth_pkg)
            case_row = app_session.get(CaseRow, bundle.case_id)
            assert case_row is not None
            char_rows = list(app_session.execute(select(CaseCharacterRow)).scalars())
            ev_rows = list(app_session.execute(select(EvidenceRow)).scalars())
            pubs = truth_repo.list_publications(truth_pkg.truth_package_id)
            assert len(pubs) == 1

            serialized_surfaces = [
                json.dumps(case_row.config),
                *(json.dumps(c.public_profile) for c in char_rows),
                *(f"{e.id} {e.title} {e.kind}" for e in ev_rows),
                *(s.model_dump_json() for s in published.knowledge_sheets.values()),
                json.dumps(published.workspace_seeds),
                json.dumps(pubs[0].published_items),
            ]
            for surface in serialized_surfaces:
                for canary in canaries:
                    assert canary not in surface, f"Truth canary leaked: {canary!r}"
                for hidden_key in HIDDEN_ONLY_FIELD_NAMES:
                    assert f'"{hidden_key}"' not in surface

            verify_no_hidden_fields(published.knowledge_sheets)
            verify_no_hidden_fields(published.workspace_seeds)
            verify_no_hidden_fields(pubs[0].published_items)

        # 7. Seal truth package and verify immutability.
        sealed = truth_repo.seal_truth_package(truth_pkg.truth_package_id, PUBLISHED_AT)
        assert sealed.sealed_at == PUBLISHED_AT
        with pytest.raises(SealedTruthError):
            truth_repo.seal_truth_package(truth_pkg.truth_package_id, PUBLISHED_AT)
    finally:
        app_engine.dispose()
        truth_engine.dispose()


def test_gate_g2_truth_is_unreachable_from_agent_modules() -> None:
    assert_no_truth_env({"DATABASE_URL": "postgresql://app:pw@127.0.0.1:5434/yourguilty"})
    violations: list[str] = []
    for pkg_name in _FORBIDDEN_IMPORTERS:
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
                            violations.append(f"{py_file.relative_to(PACKAGE_ROOT)}:{alias.name}")
                elif isinstance(node, ast.ImportFrom) and node.module:
                    if node.module == "yourguilty.truth" or node.module.startswith(
                        "yourguilty.truth."
                    ):
                        violations.append(f"{py_file.relative_to(PACKAGE_ROOT)}:{node.module}")
    assert violations == [], f"Agent/runtime modules imported truth: {violations}"
