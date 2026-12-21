"""Provider interface, registry loader, and provider-leak lint tests (HAR-002)."""

from __future__ import annotations

import ast
import json
import re
from pathlib import Path

import pytest

from yourguilty.providers import (
    GenerationRequest,
    GenerationResult,
    Message,
    ModelProfile,
    ModelRegistry,
    RegistryValidationError,
    StructuredGenerator,
    load_model_registry,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
PACKAGE_ROOT = REPO_ROOT / "backend" / "yourguilty"
MODELS_YAML = REPO_ROOT / "config" / "models.yaml"

_FORBIDDEN_PROVIDER_SDKS = frozenset({"groq", "xai_sdk", "llama_cpp", "openai", "anthropic"})
_PROVIDER_BRANCH_RE = re.compile(
    r"""\bif\s+[^\n]*\bprovider\b\s*(==|!=|\bin\b)\s*['"(]?(groq|xai|grok|llama|openai)""",
    re.IGNORECASE,
)


def _scan_provider_leaks(source: str, rel_path: str) -> list[str]:
    if rel_path.startswith("providers/"):
        return []
    violations: list[str] = []
    tree = ast.parse(source, filename=rel_path)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root = alias.name.split(".")[0]
                if root in _FORBIDDEN_PROVIDER_SDKS:
                    violations.append(f"{rel_path}: forbidden SDK import '{alias.name}'")
        elif isinstance(node, ast.ImportFrom) and node.module:
            root = node.module.split(".")[0]
            if root in _FORBIDDEN_PROVIDER_SDKS:
                violations.append(f"{rel_path}: forbidden SDK import '{node.module}'")
    if _PROVIDER_BRANCH_RE.search(source):
        violations.append(f"{rel_path}: forbidden provider-name branch outside providers/")
    return violations


class _FakeGenerator:
    def generate(self, req: GenerationRequest) -> GenerationResult:
        return GenerationResult(
            parsed={"ok": True},
            text='{"ok": true}',
            latency_ms=5,
            provider="fake",
            model="fake-1",
            structured_mode="native_schema",
        )


def test_structured_generator_protocol_runtime_check() -> None:
    fake = _FakeGenerator()
    assert isinstance(fake, StructuredGenerator)
    result = fake.generate(
        GenerationRequest(
            messages=(Message(role="user", content="hi"),),
            principal_id="prin_pros",
            call_tag="test",
        )
    )
    assert result.parsed == {"ok": True}


def test_loads_models_yaml_with_verified_groq_capabilities() -> None:
    registry = load_model_registry(MODELS_YAML)
    assert len(registry) == 5

    reasoning = registry.require("groq-reasoning")
    assert reasoning.model == "openai/gpt-oss-120b"
    assert reasoning.supports(native_schema=True, json_mode=True, tools=True)
    assert not reasoning.supports(vision=True)
    assert reasoning.rate_limits.rpm == 100
    assert reasoning.rate_limits.tpm == 8000

    multimodal = registry.require("groq-multimodal")
    assert multimodal.model == "qwen/qwen3.8-27b"
    assert multimodal.supports(native_schema=True, json_mode=True, tools=True, vision=True)

    fast = registry.require("groq-fast")
    assert fast.model == "openai/gpt-oss-20b"

    xai = registry.require("xai-main")
    assert xai.probe_status == "UNVERIFIED"
    assert not xai.is_configured

    local = registry.require("local-llama")
    assert local.is_local
    assert not local.is_configured

    assert [p.id for p in registry.matching(vision=True)] == ["groq-multimodal"]
    assert registry.matching(local_only=True) == ()


def test_registry_validation_errors(tmp_path: Path) -> None:
    bad_json = tmp_path / "bad.json"
    bad_json.write_text(json.dumps({"models": [{"id": "x"}]}), encoding="utf-8")
    with pytest.raises(RegistryValidationError):
        load_model_registry(bad_json)

    with pytest.raises(RegistryValidationError):
        load_model_registry(tmp_path / "missing.yaml")

    dup = ModelProfile(id="p1", provider="groq", model="m1")
    with pytest.raises(RegistryValidationError, match="Duplicate"):
        ModelRegistry([dup, dup])


def test_no_provider_sdk_or_branch_leaks_outside_providers() -> None:
    violations: list[str] = []
    for py_file in PACKAGE_ROOT.rglob("*.py"):
        rel = py_file.relative_to(PACKAGE_ROOT).as_posix()
        violations.extend(_scan_provider_leaks(py_file.read_text(encoding="utf-8"), rel))
    assert violations == [], f"Provider leaks detected: {violations}"


def test_provider_leak_lint_demonstrates_failure() -> None:
    sdk_leak = "import groq\n"
    assert _scan_provider_leaks(sdk_leak, "agents/prosecutor.py")

    branch_leak = "def call(provider):\n    if provider == 'groq':\n        return 1\n"
    assert _scan_provider_leaks(branch_leak, "harness/runner.py")

    # Allowed inside providers/.
    assert _scan_provider_leaks(sdk_leak + branch_leak, "providers/openai_compat.py") == []
