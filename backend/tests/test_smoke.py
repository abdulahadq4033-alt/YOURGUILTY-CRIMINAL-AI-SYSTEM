"""Smoke tests for the YOURGUILTY backend package skeleton."""

import importlib

import pytest

EXPECTED_MODULES = (
    "yourguilty",
    "yourguilty.domain",
    "yourguilty.core",
    "yourguilty.store",
    "yourguilty.permissions",
    "yourguilty.case_intelligence",
    "yourguilty.case_intelligence.ingest",
    "yourguilty.case_intelligence.retrieval",
    "yourguilty.truth",
    "yourguilty.providers",
    "yourguilty.harness",
    "yourguilty.governance",
    "yourguilty.orchestration",
    "yourguilty.agents",
    "yourguilty.api",
    "yourguilty.api.admin",
    "yourguilty.evaluation",
)


@pytest.mark.parametrize("module_name", EXPECTED_MODULES)
def test_package_modules_importable(module_name: str) -> None:
    """Verify every documented architectural package exists and is importable."""
    module = importlib.import_module(module_name)
    assert module.__name__ == module_name
