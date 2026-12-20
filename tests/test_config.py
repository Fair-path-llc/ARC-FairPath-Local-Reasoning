"""Tests for the configuration layer (``src.constants``)."""

from __future__ import annotations

import importlib

import pytest


@pytest.fixture()
def reload_constants(monkeypatch, tmp_path):
    """Reload src.constants with a clean, isolated environment.

    ``load_dotenv(override=False)`` writes straight into ``os.environ``, so any
    key left behind by an earlier import or test would silently win over the
    temp ``.env``. Clear every managed key first (monkeypatch restores them).
    """
    import src.constants as constants

    for key in constants.DEFAULT_DOT_ENV:
        monkeypatch.delenv(key, raising=False)

    for key in ("LOG_CONSOLE", "LOG_JSON", "LOG_ROTATE", "LOG_MAX_BYTES"):
        monkeypatch.delenv(key, raising=False)

    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("ARC_DIR", str(tmp_path / "arc"))
    monkeypatch.chdir(tmp_path)

    return importlib.reload(constants)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("true", True),
        ("True", True),
        ("1", True),
        ("yes", True),
        ("on", True),
        ("false", False),
        ("False", False),
        ("0", False),
        ("no", False),
        ("off", False),
        ("", False),
    ],
)
def test_get_bool_parses_env_strings(reload_constants, monkeypatch, raw, expected):
    monkeypatch.setenv("ARC_TEST_FLAG", raw)
    assert reload_constants.get_bool("ARC_TEST_FLAG", not expected) is expected


def test_get_bool_falls_back_on_unparseable(reload_constants, monkeypatch):
    monkeypatch.setenv("ARC_TEST_FLAG", "maybe")
    assert reload_constants.get_bool("ARC_TEST_FLAG", True) is True


def test_get_bool_uses_default_when_unset(reload_constants, monkeypatch):
    monkeypatch.delenv("ARC_TEST_FLAG", raising=False)
    assert reload_constants.get_bool("ARC_TEST_FLAG", False) is False


def test_get_int_parses_and_falls_back(reload_constants, monkeypatch):
    monkeypatch.setenv("ARC_TEST_INT", "42")
    assert reload_constants.get_int("ARC_TEST_INT", 0) == 42

    monkeypatch.setenv("ARC_TEST_INT", "not-an-int")
    assert reload_constants.get_int("ARC_TEST_INT", 7) == 7


def test_false_in_dotenv_disables_logging_flag(reload_constants, monkeypatch, tmp_path):
    """``LOG_CONSOLE="False"`` in .env used to stay truthy."""
    env_file = tmp_path / "arc" / ".env"
    env_file.parent.mkdir(parents=True, exist_ok=True)
    env_file.write_text('LOG_CONSOLE="False"\nLOG_ROTATE="False"\n', encoding="utf-8")

    constants = importlib.reload(reload_constants)

    assert constants.LOG_CONSOLE is False
    assert constants.LOG_ROTATE is False


def test_dotenv_in_arc_home_is_loaded(reload_constants, tmp_path):
    """doctor writes ~/arc/.env; the runtime must actually read it."""
    env_file = tmp_path / "arc" / ".env"
    env_file.parent.mkdir(parents=True, exist_ok=True)
    env_file.write_text('LOG_LEVEL="DEBUG"\n', encoding="utf-8")

    constants = importlib.reload(reload_constants)

    assert constants.LOG_LEVEL == "DEBUG"


class TestWorkspacePath:
    def test_root_is_workspace(self, reload_constants):
        root = reload_constants.workspace_path()
        assert root.exists()

    def test_sub_path_is_resolved_inside(self, reload_constants):
        resolved = reload_constants.workspace_path("a/b.txt")
        assert resolved.parent.parent == reload_constants.workspace_path()

    @pytest.mark.parametrize("escape", ["../outside.txt", "../../etc/passwd"])
    def test_path_escape_is_rejected(self, reload_constants, escape):
        with pytest.raises(ValueError, match="escape"):
            reload_constants.workspace_path(escape)

    def test_legacy_misspelling_alias_still_works(self, reload_constants):
        assert reload_constants.workspcae_path is reload_constants.workspace_path
