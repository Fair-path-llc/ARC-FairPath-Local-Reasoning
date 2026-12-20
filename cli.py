"""Backwards-compatible shim for ``python cli.py``.

The real entry point now lives in :mod:`src.cli.main` and is exposed as the
``arc`` console script via ``[project.scripts]``.
"""

from src.cli.main import app, main

__all__ = ["app", "main"]

if __name__ == "__main__":
    main()
