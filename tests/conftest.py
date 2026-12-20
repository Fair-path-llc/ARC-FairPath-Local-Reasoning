"""Shared test fixtures for the ARC test-suite.

``llama_cpp`` ships as a compiled C extension that is not installable in a
plain CI container, but several modules import it at module scope. The stub
below is injected into ``sys.modules`` before any ``src`` import so the pure
Python layers can be tested without a model or a toolchain.
"""

from __future__ import annotations

import sys
import types
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]


def _install_llama_cpp_stub() -> None:
    if "llama_cpp" in sys.modules:
        return

    module = types.ModuleType("llama_cpp")

    class Llama:  # pragma: no cover - stand-in
        def __init__(self, *args, **kwargs) -> None:
            self.args = args
            self.kwargs = kwargs

    class LlamaState:  # pragma: no cover - stand-in
        pass

    class LlamaGrammar:  # pragma: no cover - stand-in
        def __init__(self, text: str = "") -> None:
            self.text = text

        @staticmethod
        def from_string(text: str) -> "LlamaGrammar":
            return LlamaGrammar(text)

    module.Llama = Llama
    module.LlamaState = LlamaState
    module.LlamaGrammar = LlamaGrammar
    module.llama_supports_gpu_offload = lambda: False

    sys.modules["llama_cpp"] = module


_install_llama_cpp_stub()


@pytest.fixture()
def arc_home(tmp_path, monkeypatch):
    """Point ARC_DIR/workspace/model-store at a temporary directory."""
    home = tmp_path / "home"
    (home / "arc").mkdir(parents=True)

    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("ARC_DIR", str(home / "arc"))
    monkeypatch.setenv("AGENT_WORKSPACE", str(home / "arc" / "workspace"))
    monkeypatch.setenv("LLM_MODEL_STORE", str(home / "arc" / "models"))

    return home
