"""ARC command-line entry point.

Installed as the ``arc`` console script (see ``[project.scripts]``). The
repository-root ``cli.py`` is a thin shim that delegates here for backwards
compatibility with ``python cli.py``.
"""

from __future__ import annotations

import typer
from rich.traceback import install

from src.cli.commands.doctor import doctor
from src.cli.commands.models import app as models_app
from src.logger import setup_logging

install(show_locals=False)

app = typer.Typer(
    name="arc",
    add_completion=False,
    rich_markup_mode="rich",
    help="ARC — Action & Reasoning Core",
    no_args_is_help=True,
)

app.command()(doctor)

app.add_typer(
    models_app,
    name="models",
    help="Download, search, and manage local GGUF models.",
)


def main() -> None:
    """Run the CLI.

    Logging is configured here rather than at import time, so importing any
    ``src`` module no longer creates ``~/arc/workspace/agent.log``.
    """
    setup_logging()
    app()


if __name__ == "__main__":
    main()
