"""Research sub-agent — PLACEHOLDER, not implemented."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from src.agent.agent_n import AgentConfig


async def research(query: str, main_conf: "AgentConfig"):
    """Run an isolated research sub-agent for ``query``.

    Not implemented yet: the previous version called ``Agent()`` without its
    required ``config`` argument and then did nothing, so it could only ever
    raise ``TypeError``. Raises explicitly instead of silently returning None.
    """
    raise NotImplementedError(
        "subagents.researcher.research() is a placeholder and is not wired up yet"
    )
