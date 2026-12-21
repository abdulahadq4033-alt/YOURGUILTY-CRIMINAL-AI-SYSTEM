"""AgentPolicy, ExecutionLimits, and registry loader tests (HAR-001)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from yourguilty.domain.enums import Role
from yourguilty.harness import (
    AgentPolicy,
    PolicyRegistry,
    PolicyValidationError,
    load_policy_directory,
    load_policy_file,
)

POLICIES_DIR = Path(__file__).resolve().parents[2] / "config" / "policies"


def test_loads_all_initial_role_policies() -> None:
    registry = load_policy_directory(POLICIES_DIR)
    assert len(registry) == 7

    for role in Role:
        matches = registry.for_role(role)
        assert len(matches) == 1, f"Expected exactly 1 policy for {role}"
        policy = matches[0]
        assert policy.memory.can_read_other_principals is False
        assert policy.prompt_template_id
        assert policy.allowed_actions

    assert registry.require("pol_judge_v1").role is Role.JUDGE
    assert registry.get("pol_missing") is None
    with pytest.raises(KeyError, match="pol_missing"):
        registry.require("pol_missing")


@pytest.mark.parametrize(
    ("mutator", "expected_snippet"),
    [
        ({"unknown_field": 123}, "unknown_field"),
        ({"role": "superadmin"}, "role"),
        ({"allowed_actions": ["drop_database"]}, "allowed_actions"),
        ({"limits": {"max_attempts": 0}}, "max_attempts"),
        ({"limits": {"timeout_seconds": -5}}, "timeout_seconds"),
        ({"memory": {"can_read_other_principals": True}}, "can_read_other_principals"),
    ],
)
def test_invalid_policy_rejected_with_clear_error(
    tmp_path: Path,
    mutator: dict,
    expected_snippet: str,
) -> None:
    base = json.loads((POLICIES_DIR / "witness.json").read_text(encoding="utf-8"))
    base.update(mutator)
    bad_file = tmp_path / "bad.json"
    bad_file.write_text(json.dumps(base), encoding="utf-8")

    with pytest.raises(PolicyValidationError, match=expected_snippet):
        load_policy_file(bad_file)


def test_malformed_json_duplicate_id_and_missing_paths(tmp_path: Path) -> None:
    malformed = tmp_path / "broken.json"
    malformed.write_text("{not valid json", encoding="utf-8")
    with pytest.raises(PolicyValidationError, match="Malformed JSON"):
        load_policy_file(malformed)

    with pytest.raises(PolicyValidationError, match="does not exist"):
        load_policy_file(tmp_path / "missing.json")

    with pytest.raises(PolicyValidationError, match="does not exist"):
        load_policy_directory(tmp_path / "no_such_dir")

    empty_dir = tmp_path / "empty"
    empty_dir.mkdir()
    with pytest.raises(PolicyValidationError, match="No policy files"):
        load_policy_directory(empty_dir)

    unsupported = tmp_path / "policy.toml"
    unsupported.write_text("policy_id = 'x'\n", encoding="utf-8")
    with pytest.raises(PolicyValidationError, match="Unsupported policy file extension"):
        load_policy_file(unsupported)

    pol = load_policy_file(POLICIES_DIR / "witness.json")
    assert isinstance(pol, AgentPolicy)
    with pytest.raises(PolicyValidationError, match="Duplicate policy_id"):
        PolicyRegistry([pol, pol])
