"""Contract tests verifying import-linter architectural boundaries."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
PACKAGE_DIR = BACKEND_DIR / "yourguilty"
CONFIG_PATH = BACKEND_DIR / ".importlinter"


def _run_lint_imports(workdir: Path, config_path: Path) -> subprocess.CompletedProcess[str]:
    """Run import-linter against a specific working directory and config."""
    lint_exe = Path(sys.executable).with_name("lint-imports")
    if not lint_exe.exists():
        lint_exe = Path(sys.executable).with_name("lint-imports.exe")

    env = os.environ.copy()
    env["PYTHONPATH"] = str(workdir)
    return subprocess.run(
        [str(lint_exe), str(config_path), "--no-cache"],
        cwd=str(workdir),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def _create_isolated_copy(tmp_path: Path) -> tuple[Path, Path]:
    """Copy the yourguilty package source and .importlinter config to a temp dir."""
    target_pkg = tmp_path / "yourguilty"
    for source_file in PACKAGE_DIR.rglob("*.py"):
        rel = source_file.relative_to(PACKAGE_DIR)
        dest = target_pkg / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source_file, dest)
    target_cfg = tmp_path / ".importlinter"
    shutil.copy2(CONFIG_PATH, target_cfg)
    return tmp_path, target_cfg


def test_real_codebase_satisfies_import_linter_contracts() -> None:
    """The real backend package layout must satisfy all configured boundaries."""
    result = _run_lint_imports(BACKEND_DIR, CONFIG_PATH)
    assert result.returncode == 0, f"lint-imports failed:\n{result.stdout}\n{result.stderr}"


@pytest.mark.parametrize(
    ("relative_probe_path", "probe_source", "expected_contract_fragment"),
    [
        (
            "yourguilty/agents/_probe_truth_leak.py",
            "import yourguilty.truth\n",
            "truth",
        ),
        (
            "yourguilty/api/_probe_public_truth_leak.py",
            "import yourguilty.truth\n",
            "truth",
        ),
        (
            "yourguilty/domain/_probe_sibling_import.py",
            "import yourguilty.store\n",
            "Domain package must not import",
        ),
        (
            "yourguilty/agents/_probe_store_bypass.py",
            "import yourguilty.store\n",
            "Agents must not bypass",
        ),
    ],
)
def test_import_linter_rejects_forbidden_imports(
    tmp_path: Path,
    relative_probe_path: str,
    probe_source: str,
    expected_contract_fragment: str,
) -> None:
    """Deliberate boundary violations must fail import-linter."""
    workdir, cfg = _create_isolated_copy(tmp_path)
    probe_file = workdir / relative_probe_path
    probe_file.write_text(probe_source, encoding="utf-8")

    result = _run_lint_imports(workdir, cfg)
    combined_output = f"{result.stdout}\n{result.stderr}"
    assert result.returncode != 0, (
        f"Expected lint-imports to fail for {relative_probe_path}, got 0:\n{combined_output}"
    )
    assert expected_contract_fragment in combined_output


def test_import_linter_allows_admin_and_evaluation_to_import_truth(tmp_path: Path) -> None:
    """Authorized entry points (api.admin and evaluation) may import yourguilty.truth."""
    workdir, cfg = _create_isolated_copy(tmp_path)
    (workdir / "yourguilty/api/admin/_probe_allowed.py").write_text(
        "import yourguilty.truth\n",
        encoding="utf-8",
    )
    (workdir / "yourguilty/evaluation/_probe_allowed.py").write_text(
        "import yourguilty.truth\n",
        encoding="utf-8",
    )

    result = _run_lint_imports(workdir, cfg)
    assert result.returncode == 0, (
        f"Authorized truth imports failed:\n{result.stdout}\n{result.stderr}"
    )
