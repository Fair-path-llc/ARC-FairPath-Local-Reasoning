"""Tests for the agent loop's action step (``Agent.act``).

``act()`` used to be a bare ``pass``, so ``run()`` fed ``None`` into the
validator on every iteration. These tests cover tool resolution, the
``finish`` sentinel, failure wrapping, and artifact collection.
"""

from __future__ import annotations

import asyncio

from src.agent.agent_n import Agent, AgentConfig
from src.agent.llama_runtime import ModelSource
from src.agent.roles.planner import Plan
from src.agent.schema import Artifact, ToolResult


def make_agent(**kwargs) -> Agent:
    kwargs.setdefault("builtin_tools", False)
    return Agent(AgentConfig(ModelSource(model_path="/tmp/unused.gguf"), **kwargs))


async def echo(text: str, upper: bool = False) -> ToolResult:
    value = text.upper() if upper else text
    return ToolResult(success=True, summary=f"echo {len(value)} chars", data={"text": value})


async def failing() -> ToolResult:
    raise RuntimeError("boom")


def not_a_tool_result() -> str:
    return "I forgot the contract"


async def with_artifact() -> ToolResult:
    art = Artifact(type="text", name="note.txt", content="hi")
    return ToolResult(success=True, summary="wrote", artifacts=[art])


class TestAct:
    def test_unknown_tool_returns_failed_result(self) -> None:
        agent = make_agent(tools=[echo])
        result = asyncio.run(agent.act(Plan(tool="nonexistent", input={})))

        assert result.success is False
        assert "unknown tool" in result.summary
        assert "echo" in result.data["known_tools"]

    def test_calls_resolved_tool_with_input(self) -> None:
        agent = make_agent(tools=[echo])
        result = asyncio.run(
            agent.act(Plan(tool="echo", input={"text": "abc", "upper": True}))
        )

        assert result.success is True
        assert result.data["text"] == "ABC"

    def test_finish_sentinel_short_circuits(self) -> None:
        agent = make_agent(tools=[echo])
        agent.session = None

        result = asyncio.run(agent.act(Plan(tool="finish", input={})))

        assert result.success is True
        assert "finish" in result.summary

    def test_tool_exception_is_wrapped_not_raised(self) -> None:
        agent = make_agent(tools=[failing])
        result = asyncio.run(agent.act(Plan(tool="failing", input={})))

        assert result.success is False
        assert "RuntimeError" in result.summary
        assert "boom" in result.summary

    def test_tool_breaking_result_contract_is_rejected(self) -> None:
        agent = make_agent(tools=[not_a_tool_result])
        result = asyncio.run(agent.act(Plan(tool="not_a_tool_result", input={})))

        assert result.success is False
        assert "ToolResultError" in result.summary or "raised" in result.summary

    def test_sync_tools_are_supported(self) -> None:
        def sync_tool() -> ToolResult:
            return ToolResult(success=True, summary="sync ok")

        agent = make_agent(tools=[sync_tool])
        result = asyncio.run(agent.act(Plan(tool="sync_tool", input={})))

        assert result.success is True
        assert result.summary == "sync ok"

    def test_artifacts_are_collected_on_the_session(self) -> None:
        agent = make_agent(tools=[with_artifact])

        class FakeSession:
            def __init__(self) -> None:
                self.artifacts: list[Artifact] = []

        agent.session = FakeSession()  # type: ignore[assignment]
        asyncio.run(agent.act(Plan(tool="with_artifact", input={})))

        assert [a.name for a in agent.session.artifacts] == ["note.txt"]


class TestToolRegistration:
    def test_builtin_tools_disabled(self) -> None:
        assert make_agent(builtin_tools=False)._tool_map == {}

    def test_user_tools_are_not_overwritten_by_builtins(self) -> None:
        agent = make_agent(builtin_tools=True, tools=[echo])
        assert "echo" in agent._tool_map
        assert "run_bash" in agent._tool_map

    def test_tool_name_alias_resolution(self) -> None:
        agent = make_agent(builtin_tools=True)
        assert agent._resolve_tool_name("bash") == "run_bash"
        assert agent._resolve_tool_name("run_bash") == "run_bash"
        assert agent._resolve_tool_name("definitely-not-a-tool") is None


class TestValidatorSignature:
    def test_validator_accepts_session_plan_result(self) -> None:
        import inspect

        from src.agent.roles.validator import Validator

        params = list(inspect.signature(Validator.run).parameters)
        assert params == ["self", "session", "plan", "result"]
