import difflib
import inspect
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from src.agent.events import EventEmitter
from src.agent.llama_runtime import LlamaRuntime, ModelSource, RuntimeOptions
from src.agent.memory import Session, SessionState
from src.agent.policy import SandboxPolicy
from src.agent.roles import (
    Extractor,
    Plan,
    Planner,
    Synthesizer,
    ValidationResult,
    Validator,
)
from src.agent.schema import ToolResult
from src.tools.builtin import make_builtin_tools
from src.tools.utils import tool_result_validator

# Common near-misses a small model reaches for that don't match a registered
# tool name verbatim (e.g. the planner saying "bash" while the registered tool
# is "run_bash"). Extend as tools are added or renamed.
TOOL_ALIASES: dict[str, str] = {
    "bash": "run_bash",
    "shell": "run_bash",
    "sh": "run_bash",
    "python": "execute_python",
    "py": "execute_python",
    "exec": "execute_python",
    "read": "read_file",
    "cat": "read_file",
    "write": "write_file",
    "save": "write_file",
}

logger = logging.getLogger("agent")


@dataclass(slots=True)
class AgentConfig:
    model: ModelSource
    runtime: RuntimeOptions = field(
        default_factory=lambda: RuntimeOptions.auto().with_ctx(8192)
    )
    sandbox_policy: SandboxPolicy = field(
        default_factory=lambda: SandboxPolicy.default()
    )
    name: str = "Agent"
    system_prompt_addition: str = "You are a helpful AI assistant."
    tools: list[Callable] = field(default_factory=list)
    builtin_tools: bool = True
    memory: bool = False
    max_iterations: int = 10
    max_replan: int = 3
    max_consecutive_same_tool_call = 2

    @classmethod
    def from_path(cls, path: str, **kwargs):
        return cls(ModelSource(path), **kwargs)


class Agent(LlamaRuntime):
    def __init__(
        self,
        config: AgentConfig,
    ):
        super().__init__(config.model, config.runtime)
        self._config = config

        # Previously this overwrote config.tools outright, so a caller's own
        # tools were silently dropped, and `builtin_tools=False` had no effect.
        merged: dict[str, Callable] = {}

        if config.builtin_tools:
            for tool in make_builtin_tools(self, self._config.sandbox_policy):
                merged[getattr(tool, "__name__", repr(tool)).lower()] = tool

        for tool in config.tools:
            merged[getattr(tool, "__name__", repr(tool)).lower()] = tool

        self._config.tools = list(merged.values())
        self._extractor = Extractor(self)
        self._planner = Planner(
            self,
            config.tools,
        )
        self._validator = Validator(self)
        self._synth = Synthesizer(self)
        self._session: Session | None = None
        self.event: EventEmitter

        if len(config.tools) != 0:
            logger.debug(f"Following Tools are used: {config.tools}")
        else:
            logger.warning(" Attention no tools provided.")

        self._tool_map = self._build_tool_map(config.tools)

    def _build_tool_map(self, tools: list[Callable]):
        return {
            getattr(tool, "__name__", tool.__class__.__name__).lower(): tool
            for tool in tools
        }

    def _resolve_tool_name(self, name: str) -> str | None:
        """
        Resolve a planner-provided tool name to a registered tool-map key.

        Tries, in order: exact match -> known alias (TOOL_ALIASES) -> fuzzy
        match against registered names. The fuzzy step exists because grammar-
        constrained decoding guarantees valid JSON syntax, not that the "tool"
        string exactly matches a registered name — models reach for the
        colloquial name ("bash") over the registered one ("run_bash") more
        often than you'd expect. Returns None if nothing reasonable matches.
        """
        if not self._tool_map:
            return None
        if name in self._tool_map:
            return name

        alias = TOOL_ALIASES.get(name)
        if alias and alias in self._tool_map:
            return alias

        close = difflib.get_close_matches(name, self._tool_map.keys(), n=1, cutoff=0.6)
        return close[0] if close else None

    def _stop_condition(self) -> bool:
        if not self.session:
            return False

        if self.session.is_done:
            return True

        if self.session.step_index >= self._config.max_iterations:
            return True

        return False

    async def plan(self, query: str):
        self.event.thinking_started()
        _plan = await self._planner.run(query)
        self.event.thinking_finished(_plan.tool, _plan.reason, _plan.input)
        self.session.set_state.planned
        return _plan

    async def validate(self, plan: Plan, result: ToolResult) -> ValidationResult:
        validation_result = await self._validator.run(self.session, plan, result)

        if validation_result.status == "done":
            self.session.set_state.present
            # TODO Insert actual present method
            self.session.set_state.done

            if self.session.artifacts:
                for a in self.session.artifacts:
                    if not a.path:
                        continue

                    _path = Path(a.path)

                    if _path.exists():
                        continue

                    if a.content:
                        _path.write_text(a.content, "utf-8")

        elif validation_result.status == "present":
            self.session.set_state.present
            # TODO Insert actual present method
            self.session.set_state.working

        elif validation_result.status == "replan":
            self.session.set_state.replan
            if validation_result.missing:
                # TODO: Insert missing working memory
                pass
        else:
            self.session.set_state.working

        return validation_result

    async def synth(self, query: str):
        return await self._synth.run(query)

    async def act(self, plan: Plan) -> ToolResult:
        """Execute the plan step produced by the planner.

        Resolves the planner's tool name (exact -> alias -> fuzzy) and calls
        it with the planner's ``input`` mapping. Every path returns a
        ToolResult so the loop never sees a bare ``None``.
        """
        requested = str(plan.tool).strip()

        # The planner is allowed to signal completion instead of calling a tool.
        if requested.lower() == "finish":
            if self.session is not None:
                self.session.set_state.present
            return ToolResult(success=True, summary="planner signalled finish")

        resolved = self._resolve_tool_name(requested)

        if resolved is None:
            return ToolResult(
                success=False,
                summary=f"unknown tool: {requested}",
                data={
                    "tool": requested,
                    "known_tools": sorted(self._tool_map),
                },
            )

        tool = self._tool_map[resolved]

        try:
            raw = tool(**plan.input)
            if inspect.isawaitable(raw):
                raw = await raw
            tool_result_validator(raw, resolved)
        except Exception as exc:
            logger.warning("tool %s failed: %s", resolved, exc)
            return ToolResult(
                success=False,
                summary=f"tool {resolved} raised {type(exc).__name__}: {exc}",
                data={"tool": resolved},
            )

        result: ToolResult = raw

        if result.artifacts:
            self.session.artifacts.extend(result.artifacts)

        return result

    async def present(self):
        # TODO: surface the synthesized answer to the user.
        return None

    async def run(self, query: str):
        self.session = await Session.new(query, self._extractor)
        self.event = EventEmitter.with_agent_started(self.session.id)

        last_signature: tuple[str, str] | None = None
        repeats = 0

        while not self._stop_condition():
            self.session.step_index += 1

            _plan = await self.plan(query)
            result = await self.act(_plan)
            await self.validate(_plan, result)

            # Break out of loops where the model keeps requesting the exact
            # same tool call — a common failure mode for small models.
            signature = (str(_plan.tool), repr(sorted(_plan.input.items())))
            repeats = repeats + 1 if signature == last_signature else 0
            last_signature = signature

            if repeats >= self._config.max_consecutive_same_tool_call:
                logger.warning("aborting: repeated identical tool call %r", signature[0])
                self.session.set_state.error
                break

            if self.session.state in (SessionState.PRESENT, SessionState.DONE):
                break

        return self.session
