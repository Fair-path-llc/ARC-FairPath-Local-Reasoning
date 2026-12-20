"""
# SubAgent Module of Arc
A subagent for the arc project can be a actual Sub-Agent (own Agent loop) or a simple tool schema based llm call with separate context.
"""

from src.agent.subagents.generator import GeneratedContent, GenerationKind, Generator

__all__ = ["Generator", "GeneratedContent", "GenerationKind"]
