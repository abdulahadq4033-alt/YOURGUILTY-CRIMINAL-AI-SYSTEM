"""Checks verifying CI workflow and local Semgrep security rules exist and are well-formed."""

from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_ci_workflow_runs_required_checks_on_pr() -> None:
    """CI workflow must run ruff, import-linter, pytest, and semgrep on pull_request."""
    ci_file = REPO_ROOT / ".github" / "workflows" / "ci.yml"
    assert ci_file.exists(), "Expected .github/workflows/ci.yml to exist"
    content = ci_file.read_text(encoding="utf-8")

    assert "pull_request:" in content
    assert "ruff check ." in content
    assert "lint-imports" in content
    assert "pytest" in content
    assert ".semgrep/security.yml" in content
    assert "continue-on-error: true" not in content


def test_local_semgrep_ruleset_covers_core_invariants() -> None:
    """Project-owned Semgrep ruleset avoids unverified registry licenses and checks INV-03/09."""
    rules_file = REPO_ROOT / ".semgrep" / "security.yml"
    assert rules_file.exists(), "Expected .semgrep/security.yml to exist"
    content = rules_file.read_text(encoding="utf-8")

    assert "rules:" in content
    assert "yourguilty-no-truth-import-in-agent-runtime" in content
    assert "yourguilty-no-hardcoded-provider-keys" in content
    assert "yourguilty-no-eval-or-exec" in content
