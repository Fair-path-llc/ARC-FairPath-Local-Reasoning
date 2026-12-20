#!/usr/bin/env python3
"""Verify that every ``src.*`` module imports successfully.

This is the check that would have caught the repository's most serious defect:
after the package was reorganised into ``src/agent/``, 34 imports still pointed
at the old flat layout, two circular imports deadlocked the package, and
``validator.py`` pulled in a stray ``sympy`` import. Nothing imported — yet
there was no CI, so it went unnoticed.

``llama_cpp`` is a compiled extension that is not installable in a plain CI
container, so a stub is installed first. Run with only Python-only
dependencies present:

    python tools/import_check.py
"""

from __future__ import annotations

import importlib
import pkgutil
import sys
import types
from pathlib import Path

# Running `python tools/import_check.py` puts tools/ on sys.path, not the repo
# root, so `import src` would fail unless the package happens to be installed.
REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def install_llama_cpp_stub() -> None:
    """Provide the minimum surface of ``llama_cpp`` needed for import."""
    if "llama_cpp" in sys.modules:
        return

    module = types.ModuleType("llama_cpp")

    class Llama:  # noqa: D101, D106
        def __init__(self, *args, **kwargs) -> None:
            self.args = args
            self.kwargs = kwargs

    class LlamaState:  # noqa: D101
        pass

    class LlamaGrammar:  # noqa: D101
        def __init__(self, text: str = "") -> None:
            self.text = text

        @staticmethod
        def from_string(text: str) -> "LlamaGrammar":
            return LlamaGrammar(text)

    module.Llama = Llama  # type: ignore[attr-defined]
    module.LlamaState = LlamaState  # type: ignore[attr-defined]
    module.LlamaGrammar = LlamaGrammar  # type: ignore[attr-defined]
    module.llama_supports_gpu_offload = lambda: False  # type: ignore[attr-defined]

    sys.modules["llama_cpp"] = module


def main() -> int:
    install_llama_cpp_stub()

    try:
        import src
    except Exception as exc:  # pragma: no cover - fatal misconfiguration
        print(f"FATAL: cannot import the src package: {type(exc).__name__}: {exc}")
        return 1

    names = sorted(m.name for m in pkgutil.walk_packages(src.__path__, "src."))

    failures: list[str] = []

    for name in names:
        try:
            importlib.import_module(name)
        except Exception as exc:
            failures.append(f"  {name}: {type(exc).__name__}: {exc}")

    print(f"checked {len(names)} modules, {len(failures)} failure(s)")

    if failures:
        print("\n".join(failures))
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
