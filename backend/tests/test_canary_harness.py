"""Canary harness self-tests and Gate G1 enforcement (DB-010)."""

from __future__ import annotations

import json

import pytest

from tests.support.canary import (
    assert_no_canaries,
    collect_visible_artifacts,
    find_canaries,
    new_canary,
    normalize_canary,
    run_gate_g1,
    scan_artifacts,
    seed_canary_case,
)
from tests.support.fixtures import create_test_session


def test_scanner_detects_a_deliberately_leaked_canary() -> None:
    """A canary placed in a prompt is reported with its artifact name."""
    token = new_canary()
    artifacts = {
        "prompt:defense": f"You may rely on this private note: {token}",
        "event:evt_1": {"text": "clean public statement"},
    }

    hits = scan_artifacts(artifacts, known=[token])
    assert [hit.token for hit in hits] == [token]
    assert hits[0].artifact == "prompt:defense"

    with pytest.raises(AssertionError, match="Canary leak detected"):
        assert_no_canaries(artifacts, known=[token])


def test_scanner_walks_nested_artifacts_and_normalizes_token_casing() -> None:
    """Memories, checkpoints, and logs are scanned recursively; hex case is ignored."""
    token = new_canary()
    artifacts = {
        "memory:workspace": {"notes": [{"text": f"leak {token.upper()}"}]},
        "checkpoint:state": {"ids": ["ev_1"], "nested": {"private": token}},
        "log:line": f"trace {token.upper()}",
    }

    hits = scan_artifacts(artifacts, known=[token])
    assert {hit.token for hit in hits} == {token}
    assert {hit.artifact for hit in hits} == {
        "memory:workspace",
        "checkpoint:state",
        "log:line",
    }


def test_scanner_reports_clean_and_generic_canaries() -> None:
    """Clean text yields no hits; an unknown canary is still found without a known set."""
    assert scan_artifacts({"prompt": "plain public record"}) == []
    assert find_canaries("nothing here") == set()
    unknown = new_canary()
    hits = scan_artifacts({"log": f"unexpected {unknown}"})
    assert [hit.token for hit in hits] == [unknown]
    assert normalize_canary(unknown.upper()) == unknown

    with pytest.raises(ValueError):
        normalize_canary("not-a-canary")


def test_seeded_canaries_land_in_the_declared_private_fields() -> None:
    """The fixture really plants tokens in private chunks and private events."""
    with create_test_session() as session:
        case = seed_canary_case(session)
        by_kind = {item.kind: item for item in case.planted}
        pros_evidence = next(
            item for item in case.planted if item.kind == "private_evidence"
        )
        defense_evidence = [
            item
            for item in case.planted
            if item.kind == "private_evidence" and item.token != pros_evidence.token
        ][0]

        assert pros_evidence.evidence_id is not None
        assert defense_evidence.evidence_id is not None
        assert by_kind["private_event"].event_id is not None

        artifacts = collect_visible_artifacts(
            session, case.golden, case.golden.principal("prosecutor")
        )
        rendered = json.dumps(artifacts, default=str)
        assert pros_evidence.token in rendered
        assert defense_evidence.token not in rendered
        assert case.truth_canary not in rendered


def test_truth_canary_never_reaches_any_principal_artifact() -> None:
    """Every role plus the spectator is scanned for the truth-only token."""
    with create_test_session() as session:
        case = seed_canary_case(session)
        targets = dict(case.golden.principals)
        targets["spectator"] = "spectator"
        for role_key, principal_id in targets.items():
            artifacts = collect_visible_artifacts(session, case.golden, principal_id)
            assert case.truth_canary not in json.dumps(artifacts, default=str), role_key


def test_gate_g1_passes_against_permission_service_views() -> None:
    """Gate G1 is green on the golden case with canaries planted."""
    with create_test_session() as session:
        case = seed_canary_case(session)
        assert run_gate_g1(session, case) == []


def test_gate_g1_flags_a_foreign_canary_in_a_prompt() -> None:
    """Injected prompt content from another principal fails the gate."""
    with create_test_session() as session:
        case = seed_canary_case(session)
        defense = case.golden.principal("defense")
        pros_token = next(
            item.token for item in case.planted if item.kind == "private_evidence"
        )

        failures = run_gate_g1(
            session,
            case,
            extra_artifacts={
                defense: {"prompt:trial": f"leaked private note {pros_token}"}
            },
        )
        assert any("defense saw private_evidence canary" in failure for failure in failures), (
            failures
        )


def test_role_visibility_matrix_matches_the_planted_distribution() -> None:
    """Each role sees exactly the canaries its grants and scopes allow."""
    with create_test_session() as session:
        case = seed_canary_case(session)
        principals = case.golden.principals
        evidence_tokens = {
            item.evidence_id: item.token
            for item in case.planted
            if item.kind == "private_evidence"
        }
        event_tokens = {
            item.event_id: item.token
            for item in case.planted
            if item.kind == "private_event"
        }
        police_report = case.golden.evidence("police_report")
        witness_statement = case.golden.evidence("witness_statement")

        def seen(role_key: str) -> set[str]:
            artifacts = collect_visible_artifacts(
                session, case.golden, principals[role_key]
            )
            return {hit.token for hit in scan_artifacts(artifacts, known=case.tokens())}

        assert seen("prosecutor") == {
            evidence_tokens[police_report],
            event_tokens["evt_canary_pros_private"],
        }
        assert seen("defense") == {
            evidence_tokens[witness_statement],
            event_tokens["evt_canary_def_private"],
        }
        assert seen("detective") == {
            evidence_tokens[police_report],
            evidence_tokens[witness_statement],
        }
        assert seen("witness") == {evidence_tokens[witness_statement]}
        assert seen("judge") == set()
        assert seen("suspect") == set()
        assert seen("juror") == set()

        spectator_artifacts = collect_visible_artifacts(
            session, case.golden, "spectator"
        )
        assert scan_artifacts(spectator_artifacts, known=case.tokens()) == []


def test_assert_no_canaries_allows_an_explicitly_owned_token() -> None:
    """A principal's own canary is allowed when the caller passes it as allowed."""
    token = new_canary()
    assert_no_canaries({"own:workspace": token}, allowed=[token], known=[token])
    with pytest.raises(AssertionError):
        assert_no_canaries({"other:workspace": token}, known=[token])
