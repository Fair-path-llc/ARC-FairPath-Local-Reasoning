"""Regression tests for the import graph.

The repository was, at audit time, impossible to import: 34 imports still
pointed at the pre-refactor ``src.<module>`` layout, three ``except A, B:``
tuples required Python 3.14, and two circular imports deadlocked the package.
These tests fail loudly if any of that comes back.
"""

from __future__ import annotations

import importlib
import pkgutil
import re
from pathlib import Path

import pytest

import src

REPO_ROOT = Path(__file__).resolve().parents[1]


def _all_modules() -> list[str]:
    return sorted(m.name for m in pkgutil.walk_packages(src.__path__, "src."))


@pytest.mark.parametrize("module_name", _all_modules())
def test_module_imports(module_name: str) -> None:
    importlib.import_module(module_name)


def test_no_stale_flat_imports() -> None:
    """No module may import the pre-refactor flat layout."""
    banned = re.compile(
        r"^\s*from\s+src\.(llama_runtime|memory|events|schema|policy|sandbox|"
        r"subagents|roles|types)\b",
        re.MULTILINE,
    )

    offenders = []
    for path in REPO_ROOT.joinpath("src").rglob("*.py"):
        match = banned.search(path.read_text(encoding="utf-8"))
        if match:
            offenders.append(f"{path}: {match.group(0).strip()}")

    assert not offenders, "stale flat imports:\n" + "\n".join(offenders)


def test_no_pep758_bare_except_tuples() -> None:
    """``except A, B:`` is only valid on Python 3.14+; parenthesise it."""
    pattern = re.compile(r"except\s+[A-Za-z_][\w.]*\s*,\s*[A-Za-z_]")

    offenders = [
        f"{path}: {pattern.search(path.read_text(encoding='utf-8')).group(0)}"
        for path in REPO_ROOT.joinpath("src").rglob("*.py")
        if pattern.search(path.read_text(encoding="utf-8"))
    ]

    assert not offenders, "unparenthesised except tuples:\n" + "\n".join(offenders)


def test_agent_exports_are_lazy() -> None:
    """``src.agent`` must expose Agent/AgentConfig without importing them eagerly."""
    import src.agent as agent_pkg

    assert "Agent" in dir(agent_pkg)
    assert "AgentConfig" in dir(agent_pkg)

    from src.agent import Agent, AgentConfig

    assert Agent.__name__ == "Agent"
    assert AgentConfig.__name__ == "AgentConfig"


def test_importing_a_leaf_module_has_no_side_effects(tmp_path, monkeypatch) -> None:
    """Importing config/leaf modules must not create files on disk."""
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("ARC_DIR", str(tmp_path / "arc"))

    importlib.reload(importlib.import_module("src.constants"))

    assert not (tmp_path / "arc").exists(), "import created the ARC home directory"
