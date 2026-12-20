"""Tests for ToolResult and the result-producing sandbox helpers.

``ToolResult`` gained a required ``time`` field without updating any of its 26
call sites: keyword callers raised ``TypeError`` and positional callers bound
the message into ``time``. These tests pin the contract down.
"""

from __future__ import annotations

import dataclasses

import pytest

from src.agent.schema import ToolResult


def test_time_is_optional() -> None:
    result = ToolResult(success=True, summary="ok")
    assert result.time == 0.0


def test_keyword_construction_works_for_every_field() -> None:
    result = ToolResult(success=False, time=1.5, summary="boom", data={"k": "v"})
    assert (result.success, result.time, result.summary, result.data) == (
        False,
        1.5,
        "boom",
        {"k": "v"},
    )


def test_artifacts_default_to_independent_lists() -> None:
    first, second = ToolResult(success=True), ToolResult(success=True)
    assert first.artifacts is not second.artifacts


def test_no_call_site_uses_positional_message() -> None:
    """Guard against reintroducing the corrupt positional pattern."""
    import re
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    pattern = re.compile(r"ToolResult\(\s*(?:False|True)\s*,")

    offenders = [
        str(path.relative_to(root))
        for path in root.joinpath("src").rglob("*.py")
        if pattern.search(path.read_text(encoding="utf-8"))
    ]

    assert not offenders, f"positional ToolResult calls: {offenders}"


def test_dataclass_field_order_is_stable() -> None:
    """A reordering would silently rebind positional callers again."""
    names = [f.name for f in dataclasses.fields(ToolResult)]
    assert names[:3] == ["success", "time", "summary"]


@pytest.mark.parametrize(
    ("command", "fragment"),
    [
        ("", "empty command"),
        ("echo 'unbalanced", "invalid shell syntax"),
    ],
)
def test_run_bash_rejects_bad_input(command: str, fragment: str) -> None:
    from src.agent.sandbox.bash import run_bash

    result = run_bash(command)

    assert isinstance(result, ToolResult)
    assert result.success is False
    assert fragment in result.summary


def test_run_bash_records_elapsed_time() -> None:
    from src.agent.sandbox.bash import run_bash

    result = run_bash("echo hello")

    assert isinstance(result, ToolResult)
    assert isinstance(result.time, float)
    assert result.time > 0.0
