"""ARC agent package.

The agent runtime pulls in ``llama_cpp`` (a compiled extension) and the full
role pipeline. Leaf modules such as :mod:`src.agent.schema` or
:mod:`src.agent.policy` are pure Python and are imported on their own all over
the codebase, so the heavy entry points are exported lazily via PEP 562
``__getattr__`` instead of at module import time.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from src.agent.agent_n import Agent, AgentConfig

__all__ = ["Agent", "AgentConfig"]

_LAZY = {"Agent", "AgentConfig"}


def __getattr__(name: str) -> Any:
    if name in _LAZY:
        from src.agent import agent_n

        value = getattr(agent_n, name)
        globals()[name] = value  # cache so later lookups skip this path
        return value

    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list[str]:
    return sorted({*globals(), *_LAZY})
