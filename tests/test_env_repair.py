"""Tests for ``src.util.heal`` — the ``arc doctor`` .env repair path."""

from __future__ import annotations

import importlib

import pytest


@pytest.fixture()
def heal(tmp_path, monkeypatch):
    """Reload constants+heal against a temporary ARC home."""
    env_path = tmp_path / "arc" / ".env"
    env_path.parent.mkdir(parents=True, exist_ok=True)

    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("ARC_DIR", str(tmp_path / "arc"))
    monkeypatch.chdir(tmp_path)

    import src.constants as constants

    constants = importlib.reload(constants)
    monkeypatch.setattr(constants, "ENV_PATH", env_path)

    import src.util.heal as heal_module

    heal_module = importlib.reload(heal_module)
    monkeypatch.setattr(heal_module, "ENV_PATH", env_path)

    return heal_module


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        ('LOG_LEVEL="INFO"', ("LOG_LEVEL", "INFO")),
        ("LOG_LEVEL=INFO", ("LOG_LEVEL", "INFO")),
        ("  KEY = 'v'  ", ("KEY", "v")),
        ("", None),
        ("   ", None),
        ("# a comment", None),
        ("NO_EQUALS_HERE", None),
        ("=orphan", None),
    ],
)
def test_parse_env_line(heal, line, expected) -> None:
    assert heal.parse_env_line(line) == expected


def test_find_key_is_exact_not_substring(heal) -> None:
    """``LOG_LEVEL_EXTRA`` must not be reported as ``LOG_LEVEL``."""
    keys = {"LOG_LEVEL"}

    assert heal.find_key("LOG_LEVEL=DEBUG", keys) == "LOG_LEVEL"
    assert heal.find_key("LOG_LEVEL_EXTRA=1", keys) is None
    assert heal.find_key("# mentions LOG_LEVEL", keys) is None


def test_comments_and_blanks_are_not_flagged_as_wrong(heal) -> None:
    heal.ENV_PATH.write_text(
        "\n".join(
            f'{key}="{value}"'
            for key, value in heal.DEFAULT_DOT_ENV.items()
        )
        + "\n# trailing comment\n\n",
        encoding="utf-8",
    )

    wrong, missing = heal.check_missing_dot_env_entrys()

    assert wrong == []
    assert missing == []


def test_missing_keys_are_reported(heal) -> None:
    heal.ENV_PATH.write_text('LOG_LEVEL="DEBUG"\n', encoding="utf-8")

    wrong, missing = heal.check_missing_dot_env_entrys()

    assert wrong == []
    assert "ARC_DIR" in missing
    assert "LOG_LEVEL" not in missing


def test_unknown_key_is_reported_as_wrong(heal) -> None:
    heal.ENV_PATH.write_text('NOT_A_KEY="x"\n', encoding="utf-8")

    wrong, _ = heal.check_missing_dot_env_entrys()

    assert wrong == ['NOT_A_KEY="x"']


def test_repair_creates_file_and_is_idempotent(heal) -> None:
    wrong, missing = heal.check_missing_dot_env_entrys() if heal.ENV_PATH.exists() else ([], list(heal.DEFAULT_DOT_ENV))

    heal.repair_dot_env(missing, wrong)
    first = heal.ENV_PATH.read_text(encoding="utf-8")

    wrong2, missing2 = heal.check_missing_dot_env_entrys()
    assert (wrong2, missing2) == ([], [])

    heal.repair_dot_env(missing2, wrong2)
    assert heal.ENV_PATH.read_text(encoding="utf-8") == first


def test_repair_preserves_comments(heal) -> None:
    heal.ENV_PATH.write_text('# my note\nARC_DIR="~/arc"\n', encoding="utf-8")

    heal.repair_dot_env(["LOG_LEVEL"], [])

    content = heal.ENV_PATH.read_text(encoding="utf-8")
    assert "# my note" in content
    assert 'LOG_LEVEL="INFO"' in content
