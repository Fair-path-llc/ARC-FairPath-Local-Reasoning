"""Tests for the Typer CLI.

``cli.py`` imported ``src.cli.commands.models``, which did not exist, so
``arc`` raised ``ModuleNotFoundError`` before printing any help text.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest
from typer.testing import CliRunner

REPO_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def cli_app():
    """Load the repo-root ``cli.py`` as a module without executing __main__."""
    spec = importlib.util.spec_from_file_location("arc_cli", REPO_ROOT / "cli.py")
    assert spec and spec.loader

    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    return module.app


@pytest.fixture()
def runner() -> CliRunner:
    return CliRunner()


def test_root_help_lists_commands(cli_app, runner) -> None:
    result = runner.invoke(cli_app, ["--help"])

    assert result.exit_code == 0
    assert "doctor" in result.stdout
    assert "models" in result.stdout


def test_models_group_help(cli_app, runner) -> None:
    result = runner.invoke(cli_app, ["models", "--help"])

    assert result.exit_code == 0
    for command in ("list", "search", "download", "remove"):
        assert command in result.stdout


def test_models_list_on_empty_store(cli_app, runner, tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("LLM_MODEL_STORE", str(tmp_path / "models"))

    result = runner.invoke(cli_app, ["models", "list"])

    assert result.exit_code == 0
    assert "No models found" in result.stdout


def test_models_list_reports_local_models(cli_app, runner, tmp_path, monkeypatch) -> None:
    store = tmp_path / "models"
    model_dir = store / "bartowski__Tiny-GGUF"
    model_dir.mkdir(parents=True)
    (model_dir / "tiny-Q4_K_M.gguf").write_bytes(b"0")

    # The model store is resolved once at import time, so patch the value the
    # module actually reads rather than the environment variable.
    import src.util.models as models

    monkeypatch.setattr(models, "LLM_MODEL_STORE", store)

    result = runner.invoke(cli_app, ["models", "list"])

    assert result.exit_code == 0
    assert "bartowski/Tiny-GGUF" in result.stdout


def test_doctor_reports_missing_env(cli_app, runner, tmp_path, monkeypatch) -> None:
    home = tmp_path / "home"
    (home / "arc").mkdir(parents=True)
    monkeypatch.setenv("HOME", str(home))

    env_path = home / "arc" / ".env"

    import src.constants as constants
    import src.util.heal as heal

    # heal.py binds ENV_PATH at import time, so patch it there too.
    monkeypatch.setattr(constants, "ENV_PATH", env_path)
    monkeypatch.setattr(heal, "ENV_PATH", env_path)

    result = runner.invoke(cli_app, ["doctor"])

    assert "missing .env file" in result.stdout


def test_remove_requires_confirmation(cli_app, runner, tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("LLM_MODEL_STORE", str(tmp_path / "models"))

    result = runner.invoke(cli_app, ["models", "remove", "nobody/None"])

    assert result.exit_code == 1
    assert "Not installed" in result.stdout
