"""Task validator role.

Decides whether the agent is done, should keep going, or needs to replan,
based on the plan that was executed and the tool result it produced.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal, Optional

from src.agent.llama_runtime import LlamaRuntime
from src.agent.roles.planner import Plan
from src.agent.schema import ToolResult
from src.agent.types import BaseRole

if TYPE_CHECKING:
    # Import-time cycle guard: src.agent.memory imports from src.agent.roles,
    # so roles must not import memory at runtime. Only annotations need it.
    from src.agent.memory import Session


VALIDATE_PROMPT = """
ROLE: task validator

TASK:
Decide the current status of the task using the latest result, state, and artifacts.

RULES:
- Use only provided information
- Focus on whether the result completes the task goal
- If tool failed or is unknown → replan
- Prefer marking done only when clearly complete

STATUS:
- done: task is complete
- present: output is ready for user
- continue: more work needed
- replan: change approach needed
"""


@dataclass(slots=True)
class ValidationResult:
    status: Literal["done", "present", "continue", "replan"]
    reason: str
    missing: Optional[list[str]] = None

    def __post_init__(self) -> None:
        if self.missing is None:
            self.missing = []


def build_validator_prompt(
    session: Session,
    plan: Plan,
    result: ToolResult,
) -> str:
    """Render the validator prompt for one executed step.

    Takes explicit inputs instead of reading ambient state — the previous
    implementation referenced an undefined ``state`` name, so it could
    never have produced a prompt.
    """
    # Session.initial_memory is the extracted intent/goals for this run.
    memory = getattr(session, "initial_memory", None)
    goal = getattr(memory, "intent", "") or getattr(session, "query", "")

    goals = list(getattr(memory, "goals", []) or [])
    constraints = list(getattr(memory, "constrains", []) or [])
    facts = list(getattr(memory, "facts", []) or [])

    artifacts = [
        {
            "type": a.type,
            "name": a.name,
            "description": a.description,
            "tags": a.tags[:4] if a.tags else [],
            "path": a.path,
        }
        for a in result.artifacts
    ]

    return f"""
GOAL:
{goal}

STATE:
status: {getattr(session, "state", "")}
step_index: {getattr(session, "step_index", 0)}

GOALS:
{json.dumps(goals, ensure_ascii=False)}

CONSTRAINTS:
{json.dumps(constraints, ensure_ascii=False)}

KNOWN_FACTS:
{json.dumps(facts, ensure_ascii=False)}

LAST_ACTION:
tool: {plan.tool}
reason: {plan.reason}
input: {json.dumps(plan.input, ensure_ascii=False, separators=(",", ":"))}

LAST_RESULT:
success: {str(result.success).lower()}
summary: {result.summary}
data: {json.dumps(result.data, ensure_ascii=False, separators=(",", ":"))}

RESULT_ARTIFACTS:
{json.dumps(artifacts, ensure_ascii=False, indent=2)}
"""


class Validator(BaseRole[ValidationResult]):
    system_prompt = VALIDATE_PROMPT
    output_schema = ValidationResult

    def __init__(
        self, runtime: LlamaRuntime, tokens: int = 100, temperature: float = 0
    ) -> None:
        super().__init__(runtime, tokens, temperature)

    async def run(  # type: ignore[override]
        self,
        session: Session,
        plan: Plan,
        result: ToolResult,
    ) -> ValidationResult:
        prompt = build_validator_prompt(session, plan, result)
        return await super().run(prompt)
