"""Bundle publisher, grant isolation, and canary leak tests (TRU-006, INV-03)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import create_engine, event, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from yourguilty.domain.enums import MediaType, Role, Vote
from yourguilty.permissions.service import PermissionService
from yourguilty.store.db import AppBase, TruthBase
from yourguilty.store.models.core import AgentRow, CaseCharacterRow, CaseRow, UserRow
from yourguilty.store.models.evidence import EvidenceRow
from yourguilty.store.models.trial import TrialRow
from yourguilty.truth.publish import (
    HiddenTruthLeakError,
    PublishConflictError,
    build_knowledge_sheets,
    publish_case_bundle,
    verify_no_hidden_fields,
)
from yourguilty.truth.schemas import (
    HIDDEN_ONLY_FIELD_NAMES,
    BeliefRecord,
    BundleEvidenceItem,
    BundleManifest,
    BundlePublicCharacter,
    CaseBundle,
    EvidenceOrigin,
    InitialDistribution,
    Place,
    PlantedContradiction,
    PresenceInterval,
    TravelEdge,
    TrueEvent,
    TruthCharacterProfile,
    TruthPackage,
    TruthRef,
)
from yourguilty.truth.store import TruthRepository
from yourguilty.truth.validators import TruthValidationError

BASE = datetime(2026, 12, 21, 20, 0, tzinfo=UTC)
SHA = "c" * 64


def _ts(minutes: int) -> datetime:
    return BASE + timedelta(minutes=minutes)


def _make_engines() -> tuple[Engine, Engine]:
    app_engine = create_engine("sqlite:///:memory:", future=True)
    AppBase.metadata.create_all(app_engine)

    truth_engine = create_engine("sqlite:///:memory:", future=True)

    @event.listens_for(truth_engine, "connect")
    def _attach_truth(dbapi_conn, _record) -> None:
        dbapi_conn.execute("ATTACH DATABASE ':memory:' AS truth")

    TruthBase.metadata.create_all(truth_engine)
    return app_engine, truth_engine


def _sample_truth_package() -> TruthPackage:
    return TruthPackage(
        truth_package_id="tpkg_pub",
        case_id="case_pub",
        seed=99,
        generator_version="golden-1.0",
        culprit_character_id="char_suspect",
        verdict_truth=Vote.GUILTY,
        summary="CANARY_SUMMARY_ROHAN_TOOK_THE_KEY_AT_2130",
        places=(
            Place(place_id="pl_gate", name="Gate", connected_to=("pl_office",)),
            Place(place_id="pl_office", name="Office", connected_to=("pl_gate",)),
        ),
        travel_matrix=(
            TravelEdge(from_place_id="pl_gate", to_place_id="pl_office", min_travel_seconds=60),
        ),
        characters=(
            TruthCharacterProfile(
                character_id="char_suspect",
                name="Rohan",
                role="suspect",
                background="Night guard on duty.",
                motive="CANARY_MOTIVE_GAMBLING_DEBT_CONCEALMENT",
                involvement_level="culprit",
                presence=(
                    PresenceInterval(
                        character_id="char_suspect",
                        place_id="pl_office",
                        t_start=_ts(0),
                        t_end=_ts(20),
                    ),
                ),
            ),
            TruthCharacterProfile(
                character_id="char_w1",
                name="Meera",
                role="witness",
                background="Desk clerk.",
                presence=(
                    PresenceInterval(
                        character_id="char_w1",
                        place_id="pl_gate",
                        t_start=_ts(0),
                        t_end=_ts(20),
                    ),
                ),
            ),
        ),
        true_events=(
            TrueEvent(
                event_id="te_1",
                t_start=_ts(5),
                t_end=_ts(10),
                place_id="pl_office",
                actors=("char_suspect",),
                action="Unlocked safe.",
                visible_to_witnesses=("char_w1",),
            ),
        ),
        belief_records=(
            BeliefRecord(
                belief_id="bel_w1",
                holder_character_id="char_w1",
                about_event_ids=("te_1",),
                content="Saw someone unlock the office safe.",
                source="saw",
                confidence="certain",
                relation_to_truth="accurate",
                distortion_note="CANARY_DISTORTION_NONE_BUT_HIDDEN",
            ),
            BeliefRecord(
                belief_id="bel_s1",
                holder_character_id="char_suspect",
                about_event_ids=("te_1",),
                content="Was outside checking the rear fence.",
                source="saw",
                confidence="certain",
                relation_to_truth="fabricated",
                motive="CANARY_BELIEF_MOTIVE_HIDE_ENTRY",
            ),
        ),
        evidence_origins=(
            EvidenceOrigin(
                evidence_id="ev_pros_only",
                origin_event_ids=("te_1",),
                what_it_truly_shows="CANARY_ORIGIN_UNALTERED_CCTV_PROOF",
                authenticity="authentic",
                reliability=0.95,
            ),
            EvidenceOrigin(
                evidence_id="ev_def_only",
                origin_event_ids=("te_1",),
                what_it_truly_shows="Duty roster signed earlier.",
                authenticity="authentic",
                reliability=0.70,
            ),
        ),
        planted_contradictions=(
            PlantedContradiction(
                pc_id="pc_1",
                a_ref=TruthRef(kind="belief", ref_id="bel_s1"),
                b_ref=TruthRef(kind="evidence", ref_id="ev_pros_only"),
                explanation="CANARY_CONTRADICTION_EXPLANATION_SECRET",
            ),
        ),
    )


def _sample_bundle(pkg: TruthPackage) -> CaseBundle:
    sheets = build_knowledge_sheets(
        pkg,
        {"char_w1": "prin_w1", "char_suspect": "prin_s1"},
    )
    return CaseBundle(
        case_id=pkg.case_id,
        title="Published Golden Case",
        jurisdiction_profile="fictional",
        public_brief="A key vanished from the office safe.",
        manifest=BundleManifest(
            case_id=pkg.case_id,
            bundle_version="1.0",
            generator_version="golden-1.0",
            seed=pkg.seed,
            file_hashes={"brief.md": SHA},
            bundle_sha256=SHA,
            created_at=BASE,
        ),
        characters=(
            BundlePublicCharacter(character_id="char_w1", name="Meera", role="witness"),
            BundlePublicCharacter(character_id="char_suspect", name="Rohan", role="suspect"),
        ),
        evidence=(
            BundleEvidenceItem(
                evidence_id="ev_pros_only",
                kind="cctv",
                title="Office CCTV",
                media_type=MediaType.IMAGE,
                file_path="evidence/ev_pros_only.jpg",
                sha256=SHA,
                owner_principal_id="prin_pros",
            ),
            BundleEvidenceItem(
                evidence_id="ev_def_only",
                kind="document",
                title="Duty Roster",
                media_type=MediaType.PDF,
                file_path="evidence/ev_def_only.pdf",
                sha256=SHA,
                owner_principal_id="prin_def",
            ),
        ),
        knowledge_sheets=sheets,
        initial_distribution=InitialDistribution(
            grants_by_principal={
                "prin_pros": ("ev_pros_only",),
                "prin_def": ("ev_def_only",),
            },
            knowledge_sheets_by_principal={"prin_w1": "ks_char_w1", "prin_s1": "ks_char_suspect"},
            workspace_seeds_by_principal={
                "prin_pros": ("Review CCTV timeline.",),
                "prin_def": ("Check duty roster alibi.",),
            },
        ),
    )


def test_knowledge_sheets_strip_hidden_truth_fields_and_canaries() -> None:
    pkg = _sample_truth_package()
    sheets = build_knowledge_sheets(pkg, {"char_w1": "prin_w1", "char_suspect": "prin_s1"})
    assert len(sheets) == 2

    for sheet in sheets:
        dumped = sheet.model_dump_json()
        for forbidden_key in ("relation_to_truth", "motive", "distortion_note", "about_event_ids"):
            assert f'"{forbidden_key}"' not in dumped
        assert "CANARY_" not in dumped
        verify_no_hidden_fields(sheet)


def test_publish_enforces_initial_grants_via_permission_service_and_logs_publication() -> None:
    app_engine, truth_engine = _make_engines()
    try:
        truth_repo = TruthRepository.from_engine(truth_engine)
        pkg = _sample_truth_package()
        truth_repo.save_truth_package(pkg)
        bundle = _sample_bundle(pkg)

        with Session(app_engine) as app_session:
            app_session.add(UserRow(id="user_owner", email="owner@example.com"))
            app_session.commit()

            result = publish_case_bundle(
                bundle,
                app_session=app_session,
                truth_repo=truth_repo,
                owner_id="user_owner",
                published_at=_ts(30),
                truth_package=pkg,
            )
            assert result.case_id == "case_pub"
            assert result.grant_count == 2
            assert set(result.evidence_ids) == {"ev_pros_only", "ev_def_only"}

            # Register agents and a trial to verify PermissionService enforcement.
            app_session.add_all(
                [
                    AgentRow(
                        id="ag_pros",
                        case_id=pkg.case_id,
                        principal_id="prin_pros",
                        role=Role.PROSECUTOR.value,
                        policy_id="pol_pros",
                        model_profile="default",
                    ),
                    AgentRow(
                        id="ag_def",
                        case_id=pkg.case_id,
                        principal_id="prin_def",
                        role=Role.DEFENSE.value,
                        policy_id="pol_def",
                        model_profile="default",
                    ),
                    TrialRow(
                        id="trial_pub",
                        case_id=pkg.case_id,
                        current_phase="opening",
                        state_version=1,
                    ),
                ]
            )
            app_session.commit()

            perms = PermissionService(app_session)
            assert perms.allowed_evidence_ids("prin_pros", "trial_pub") == {"ev_pros_only"}
            assert perms.allowed_evidence_ids("prin_def", "trial_pub") == {"ev_def_only"}
            assert not perms.can_read_evidence("prin_def", "ev_pros_only", "trial_pub")
            assert not perms.can_read_evidence("prin_pros", "ev_def_only", "trial_pub")

            # Canary check on stored public character profiles.
            chars = list(app_session.execute(select(CaseCharacterRow)).scalars())
            assert len(chars) == 2
            for char in chars:
                assert "CANARY_" not in repr(char.public_profile)
                assert not (set(char.public_profile.keys()) & HIDDEN_ONLY_FIELD_NAMES)

        # Publication log recorded IDs & hash without private content or canaries.
        pubs = truth_repo.list_publications(pkg.truth_package_id)
        assert len(pubs) == 1
        assert pubs[0].bundle_sha256 == SHA
        assert "CANARY_" not in repr(pubs[0].published_items)

        # Re-publishing the same bundle is idempotent for grants.
        with sessionmaker(bind=app_engine)() as second_session:
            result2 = publish_case_bundle(
                bundle,
                app_session=second_session,
                truth_repo=truth_repo,
                owner_id="user_owner",
                published_at=_ts(35),
                truth_package=None,
            )
            assert result2.grant_count == 0
    finally:
        app_engine.dispose()
        truth_engine.dispose()


def test_publish_aborts_before_writes_on_invalid_truth_or_canary_leak() -> None:
    app_engine, truth_engine = _make_engines()
    try:
        truth_repo = TruthRepository.from_engine(truth_engine)
        pkg = _sample_truth_package()
        truth_repo.save_truth_package(pkg)

        # Invalid truth package (dangling culprit) aborts before any DB writes.
        invalid_pkg = pkg.model_copy(update={"culprit_character_id": "char_ghost"})
        bundle = _sample_bundle(pkg)
        with Session(app_engine) as app_session:
            app_session.add(UserRow(id="user_owner", email="owner@example.com"))
            app_session.commit()

            with pytest.raises(TruthValidationError):
                publish_case_bundle(
                    bundle,
                    app_session=app_session,
                    truth_repo=truth_repo,
                    owner_id="user_owner",
                    published_at=_ts(30),
                    truth_package=invalid_pkg,
                )
            assert app_session.get(CaseRow, pkg.case_id) is None
            assert list(app_session.execute(select(EvidenceRow)).scalars()) == []

            # Canary leak inside workspace seeds raises HiddenTruthLeakError before writes.
            leaky_bundle = bundle.model_copy(
                update={
                    "initial_distribution": bundle.initial_distribution.model_copy(
                        update={
                            "workspace_seeds_by_principal": {
                                "prin_pros": (pkg.summary,),
                            }
                        }
                    )
                }
            )
            with pytest.raises(HiddenTruthLeakError):
                publish_case_bundle(
                    leaky_bundle,
                    app_session=app_session,
                    truth_repo=truth_repo,
                    owner_id="user_owner",
                    published_at=_ts(30),
                    truth_package=pkg,
                )
            assert app_session.get(CaseRow, pkg.case_id) is None

            # Unknown evidence ID in grants raises PublishConflictError.
            bad_grant_bundle = bundle.model_copy(
                update={
                    "initial_distribution": InitialDistribution(
                        grants_by_principal={"prin_pros": ("ev_nonexistent",)}
                    )
                }
            )
            with pytest.raises(PublishConflictError):
                publish_case_bundle(
                    bad_grant_bundle,
                    app_session=app_session,
                    truth_repo=truth_repo,
                    owner_id="user_owner",
                    published_at=_ts(30),
                    truth_package=pkg,
                )

        # Standalone hidden-key check.
        with pytest.raises(HiddenTruthLeakError, match="relation_to_truth"):
            verify_no_hidden_fields({"nested": [{"relation_to_truth": "fabricated"}]})
    finally:
        app_engine.dispose()
        truth_engine.dispose()
