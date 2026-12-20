"""Tests for the validator role.

``validator.py`` could not be imported at all before the audit: it pulled in
``sympy`` via an accidental IDE auto-import, used an undefined ``T`` in a
return annotation, referenced an undefined ``state`` inside the prompt
builder, and imported its own package in a cycle.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from src.agent.roles.planner import Plan
from src.agent.roles.validator import (
    ValidationResult,
    Validator,
    build_validator_prompt,
)
from src.agent.schema import Artifact, ToolResult

REPO_ROOT = Path(__file__).resolve().parents[1]


class FakeMemory:
    intent = "tidy the workspace"
    goals = ["remove empty files"]
    constrains = ["never touch real content"]
    facts = ["3 files inspected"]


class FakeSession:
    query = "clean up my files"
    initial_memory = FakeMemory()
    state = "working"
    step_index = 2


def test_no_sympy_dependency() -> None:
    """An accidental ``from sympy...`` import used to break every install."""
    source = (REPO_ROOT / "src" / "agent" / "roles" / "validator.py").read_text(
        encoding="utf-8"
    )
    tree = ast.parse(source)

    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
        elif isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)

    assert "sympy" not in imported


def test_validator_does_not_import_its_own_package() -> None:
    """``from src.agent.roles import ...`` inside roles/ created a cycle."""
    source = (REPO_ROOT / "src" / "agent" / "roles" / "validator.py").read_text(
        encoding="utf-8"
    )
    assert "from src.agent.roles import" not in source


def test_prompt_renders_all_sections() -> None:
    plan = Plan(tool="read_file", reason="need contents", input={"path": "a.txt"})
    result = ToolResult(
        success=True,
        summary="read a.txt",
        data={"size": 12},
        artifacts=[Artifact(type="text", name="a.txt", path="a.txt")],
    )

    prompt = build_validator_prompt(FakeSession(), plan, result)

    assert "tidy the workspace" in prompt
    assert "remove empty files" in prompt
    assert "read_file" in prompt
    assert "need contents" in prompt
    assert "read a.txt" in prompt
    assert '"size":12' in prompt
    assert "a.txt" in prompt


def test_prompt_survives_empty_session() -> None:
    """No AttributeError when memory fields are absent."""

    class BareSession:
        query = "do something"
        state = "new"
        step_index = 0

    prompt = build_validator_prompt(
        BareSession(), Plan(), ToolResult(success=False)
    )  # type: ignore[arg-type]

    assert "do something" in prompt


@pytest.mark.parametrize("status", ["done", "present", "continue", "replan"])
def test_validation_result_accepts_all_statuses(status: str) -> None:
    result = ValidationResult(status=status, reason="because")  # type: ignore[arg-type]
    assert result.status == status
    assert result.missing == []


def test_missing_list_is_independent_per_instance() -> None:
    first = ValidationResult(status="continue", reason="a")
    second = ValidationResult(status="continue", reason="b")

    first.missing.append("x")

    assert second.missing == []


def test_validator_binds_llama_runtime_as_output_schema() -> None:
    assert Validator.output_schema is ValidationResult
