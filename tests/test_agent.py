import asyncio
import json
from collections.abc import AsyncGenerator

import pytest

from agent.agent import Agent
from agent.agent_events import AgentMessageEvent, AgentProgressEvent, AgentToolEvent
from agent.agent_middleware import (
    AfterModelHookContext,
    AfterModelPatch,
    AfterToolUseHookContext,
    AfterToolUsePatch,
    AgentRunContextPatch,
    AgentRunHookContext,
    AgentStepHookContext,
    BeforeToolUseResult,
    ModelContextPatch,
    ModelHookContext,
    ToolUseHookContext,
)
from coding.tools.list_files_tool import ListFilesTool
from foundation.messages import Message, TextContent, ToolResultContent, ToolUseContent
from foundation.mock_model_provider import MockModelProvider
from foundation.model import Model
from foundation.model_provider import ModelContext, ModelProvider
from foundation.tool_result import ok_tool_result


class EchoTool:
    name = "echo"
    description = "Echo a value"
    input_schema = {
        "type": "object",
        "properties": {"value": {"type": "string"}},
        "required": ["value"],
    }

    async def invoke(self, tool_input: dict[str, str]) -> str:
        return f"echo:{tool_input['value']}"


class ObservingEchoTool(EchoTool):
    def __init__(self, events: list[str]):
        self.events = events

    async def invoke(self, tool_input: dict[str, str]) -> str:
        self.events.append(f"tool:{tool_input['value']}")
        return await super().invoke(tool_input)


class FailingTool:
    name = "explode"
    description = "Raise an error"
    input_schema = {
        "type": "object",
        "properties": {},
    }

    async def invoke(self, tool_input: dict[str, str]) -> str:
        raise RuntimeError("boom")


class StructuredEchoTool:
    name = "structured_echo"
    description = "Return a structured tool result"
    input_schema = {
        "type": "object",
        "properties": {"value": {"type": "string"}},
        "required": ["value"],
    }

    async def invoke(self, tool_input: dict[str, str]) -> dict[str, object]:
        return ok_tool_result("echoed value", {"value": tool_input["value"]})


class CoordinatedTool:
    description = "Coordinate parallel starts"
    input_schema = {
        "type": "object",
        "properties": {},
    }

    def __init__(
        self,
        name: str,
        result: str,
        started_names: list[str],
        counter: dict[str, int],
        all_started: asyncio.Event,
        release_event: asyncio.Event,
        delay: float,
        total_tools: int = 2,
    ):
        self.name = name
        self.result = result
        self.started_names = started_names
        self.counter = counter
        self.all_started = all_started
        self.release_event = release_event
        self.delay = delay
        self.total_tools = total_tools

    async def invoke(self, tool_input: dict[str, str]) -> str:
        self.started_names.append(self.name)
        self.counter["count"] += 1
        if self.counter["count"] == self.total_tools:
            self.all_started.set()

        await self.release_event.wait()
        await asyncio.sleep(self.delay)
        return self.result


class BlockingStreamProvider(ModelProvider):
    def __init__(self, started: asyncio.Event, release: asyncio.Event):
        self.started = started
        self.release = release

    async def invoke(self, context: ModelContext) -> Message:
        raise NotImplementedError

    async def stream(self, context: ModelContext) -> AsyncGenerator[Message]:
        self.started.set()
        await self.release.wait()
        if context.cancel_event is not None and context.cancel_event.is_set():
            raise RuntimeError("Model stream aborted")
        yield Message(
            role="assistant",
            content=[TextContent(type="text", text="released")],
        )


class RecordingMiddleware:
    def __init__(self, calls: list[str]):
        self.calls = calls

    async def before_agent_run(self, context: AgentRunHookContext) -> AgentRunContextPatch | None:
        self.calls.append(f"before_agent_run:{context.run_context.base_prompt}")
        return AgentRunContextPatch(base_prompt=context.run_context.base_prompt + " [run]")

    async def before_agent_step(self, context: AgentStepHookContext) -> AgentRunContextPatch | None:
        self.calls.append(f"before_agent_step:{context.step_index}:{context.run_context.base_prompt}")
        return AgentRunContextPatch(base_prompt=context.run_context.base_prompt + f" [step-{context.step_index}]")

    async def before_model(self, context: ModelHookContext) -> ModelContextPatch | None:
        self.calls.append(f"before_model:{context.step_index}:{context.model_context.prompt}")
        return ModelContextPatch(prompt=context.model_context.prompt + " [model]")

    async def after_model(self, context: AfterModelHookContext) -> AfterModelPatch | None:
        self.calls.append(f"after_model:{context.step_index}")
        return None

    async def after_agent_step(self, context: AgentStepHookContext) -> AgentRunContextPatch | None:
        self.calls.append(f"after_agent_step:{context.step_index}")
        return None

    async def after_agent_run(self, context: AgentRunHookContext) -> AgentRunContextPatch | None:
        self.calls.append("after_agent_run")
        return None


class RewritingMiddleware:
    def __init__(self, tool_events: list[str] | None = None):
        self.tool_events = tool_events if tool_events is not None else []

    async def before_model(self, context: ModelHookContext) -> ModelContextPatch | None:
        return ModelContextPatch(prompt=context.model_context.prompt + " [rewritten]")

    async def after_model(self, context: AfterModelHookContext) -> AfterModelPatch | None:
        if context.step_index != 1:
            return None

        first_content = context.message.content[0] if context.message.content else None
        if not isinstance(first_content, ToolUseContent) or first_content.id != "call-original":
            return None

        return AfterModelPatch(
            message=Message(
                role="assistant",
                content=[
                    ToolUseContent(
                        type="tool_use",
                        id="call-rewritten",
                        name="echo",
                        input={"value": "rewritten"},
                    )
                ],
            )
        )

    async def before_tool_use(self, context: ToolUseHookContext) -> BeforeToolUseResult | None:
        self.tool_events.append(f"before_tool_use:{context.tool_use.name}:{context.tool_use.input}")
        if context.tool_use.name == "skip_me":
            return BeforeToolUseResult(
                skip=True,
                result_message=Message(
                    role="tool",
                    content=[
                        ToolResultContent(
                            type="tool_result",
                            tool_use_id=context.tool_use.id,
                            content="skipped by middleware",
                        )
                    ],
                ),
            )
        return BeforeToolUseResult(
            tool_use=ToolUseContent(
                type="tool_use",
                id=context.tool_use.id,
                name=context.tool_use.name,
                input={"value": "middleware-updated"},
            )
        )

    async def after_tool_use(self, context: AfterToolUseHookContext) -> AfterToolUsePatch | None:
        self.tool_events.append(f"after_tool_use:{context.tool_use.name}")
        return AfterToolUsePatch(
            result_message=Message(
                role="tool",
                content=[
                    ToolResultContent(
                        type="tool_result",
                        tool_use_id=context.tool_use.id,
                        content="after-tool-use",
                    )
                ],
            )
        )


class HistoryRewritingMiddleware:
    async def before_agent_step(self, context: AgentStepHookContext) -> AgentRunContextPatch | None:
        if context.step_index != 1:
            return None
        preload = context.run_context.history[0]
        rewritten = Message(role="assistant", content=[TextContent(type="text", text="middleware rewrite")])
        return AgentRunContextPatch(history=[preload, rewritten])


@pytest.mark.asyncio
async def test_agent_appends_user_and_assistant_messages():
    assistant_response = Message(
        role="assistant",
        content=[
            TextContent(type="text", text="Hello from assistant"),
        ],
    )

    provider = MockModelProvider(responses=[assistant_response])
    model = Model(name="mock_model", provider=provider)
    agent = Agent(model=model, prompt="You are a helpful assistant")

    result = await agent.run("hello")

    assert result == assistant_response
    assert len(agent.messages) == 2

    first_message = agent.messages[0]
    second_message = agent.messages[1]

    assert first_message.role == "user"
    assert second_message.role == "assistant"
    assert first_message.content[0].type == "text"
    assert first_message.content[0].text == "hello"
    assert second_message == assistant_response


@pytest.mark.asyncio
async def test_agent_preserves_pinned_messages_in_model_context() -> None:
    preload = Message(role="user", content=[TextContent(type="text", text="Repo policy")])
    final_response = Message(
        role="assistant",
        content=[TextContent(type="text", text="done")],
    )
    provider = MockModelProvider(responses=[final_response])
    agent = Agent(
        model=Model(name="mock_model", provider=provider),
        prompt="base",
        messages=[preload],
    )

    result = await agent.run("start")

    assert result == final_response
    assert provider.calls[0].messages == [
        preload,
        Message(role="user", content=[TextContent(type="text", text="start")]),
    ]
    assert agent.messages == [
        preload,
        Message(role="user", content=[TextContent(type="text", text="start")]),
        final_response,
    ]


@pytest.mark.asyncio
async def test_agent_uses_shared_context_trimming_for_model_messages() -> None:
    preload = Message(role="user", content=[TextContent(type="text", text="Repo policy")])
    first_response = Message(
        role="assistant",
        content=[TextContent(type="text", text="first reply")],
    )
    second_response = Message(
        role="assistant",
        content=[TextContent(type="text", text="second reply")],
    )
    provider = MockModelProvider(responses=[first_response, second_response])
    agent = Agent(
        model=Model(name="mock_model", provider=provider),
        prompt="base",
        messages=[preload],
        max_context_messages=2,
    )

    await agent.run("first")
    result = await agent.run("second")

    assert result == second_response
    assert provider.calls[1].messages == [
        preload,
        first_response,
        Message(role="user", content=[TextContent(type="text", text="second")]),
    ]


@pytest.mark.asyncio
async def test_agent_keeps_preload_messages_in_pinned_prefix_after_multiple_runs() -> None:
    preload = Message(role="user", content=[TextContent(type="text", text="Repo policy")])
    first = Message(role="assistant", content=[TextContent(type="text", text="one")])
    second = Message(role="assistant", content=[TextContent(type="text", text="two")])
    provider = MockModelProvider(responses=[first, second])
    agent = Agent(
        model=Model(name="mock_model", provider=provider),
        prompt="base",
        messages=[preload],
        max_context_messages=2,
    )

    await agent.run("first")
    await agent.run("second")

    assert provider.calls[1].messages == [
        preload,
        first,
        Message(role="user", content=[TextContent(type="text", text="second")]),
    ]
    assert agent.messages[0] == preload


@pytest.mark.asyncio
async def test_agent_stream_yields_cumulative_snapshots_and_persists_only_final_turn():
    partial_response = Message(
        role="assistant",
        content=[TextContent(type="text", text="Hel")],
        streaming=True,
    )
    final_response = Message(
        role="assistant",
        content=[TextContent(type="text", text="Hello")],
    )

    provider = MockModelProvider(stream_responses=[[partial_response, final_response]])
    agent = Agent(
        model=Model(name="mock_model", provider=provider),
        prompt="You are a helpful assistant",
    )

    results = []
    async for message in agent.stream("hello"):
        results.append(message)

    assert results == [partial_response, final_response]
    assert [message.role for message in agent.messages] == ["user", "assistant"]
    assert agent.messages[1] == final_response


@pytest.mark.asyncio
async def test_agent_run_collects_final_stream_snapshot_and_skips_partial_history():
    partial_response = Message(
        role="assistant",
        content=[TextContent(type="text", text="wor")],
        streaming=True,
    )
    final_response = Message(
        role="assistant",
        content=[TextContent(type="text", text="world")],
    )

    provider = MockModelProvider(stream_responses=[[partial_response, final_response]])
    agent = Agent(
        model=Model(name="mock_model", provider=provider),
        prompt="You are a helpful assistant",
    )

    result = await agent.run("hello")

    assert result == final_response
    assert partial_response not in agent.messages
    assert agent.messages == [
        Message(role="user", content=[TextContent(type="text", text="hello")]),
        final_response,
    ]


@pytest.mark.asyncio
async def test_agent_executes_list_files_tool_and_continues(tmp_path):
    (tmp_path / "alpha.txt").write_text("alpha")
    (tmp_path / "beta.txt").write_text("beta")
    first_response = Message(
        role="assistant",
        content=[
            ToolUseContent(
                type="tool_use",
                id="tool-call-1",
                name="list_files",
                input={"path": str(tmp_path)},
            )
        ],
    )
    final_response = Message(
        role="assistant",
        content=[TextContent(type="text", text="finished")],
    )

    provider = MockModelProvider(responses=[first_response, final_response])
    agent = Agent(
        model=Model(name="mock_model", provider=provider),
        prompt="You are a helpful assistant",
        tools=[ListFilesTool()],
    )

    result = await agent.run("start")

    assert result == final_response
    assert len(provider.calls) == 2
    assert [message.role for message in agent.messages] == ["user", "assistant", "tool", "assistant"]
    tool_result = agent.messages[2].content[0]
    assert isinstance(tool_result, ToolResultContent)
    assert tool_result.tool_use_id == "tool-call-1"
    assert f"Listed 2 entries under {tmp_path}" in tool_result.content
    assert "alpha.txt" in tool_result.content
    assert "beta.txt" in tool_result.content


@pytest.mark.asyncio
async def test_agent_continues_after_tool_result_until_final_answer():
    first_response = Message(
        role="assistant",
        content=[
            ToolUseContent(
                type="tool_use",
                id="tool-call-1",
                name="echo",
                input={"value": "hello"},
            )
        ],
    )
    final_response = Message(
        role="assistant",
        content=[TextContent(type="text", text="finished")],
    )

    provider = MockModelProvider(responses=[first_response, final_response])
    agent = Agent(
        model=Model(name="mock_model", provider=provider),
        prompt="You are a helpful assistant",
        tools=[EchoTool()],
    )

    result = await agent.run("start")

    assert result == final_response
    assert len(provider.calls) == 2
    assert [message.role for message in agent.messages] == ["user", "assistant", "tool", "assistant"]
    assert agent.messages[2] == Message(
        role="tool",
        content=[
            ToolResultContent(
                type="tool_result",
                tool_use_id="tool-call-1",
                content="echo:hello",
            )
        ],
    )


@pytest.mark.asyncio
async def test_agent_messages_remains_a_derived_view_after_tool_execution() -> None:
    first_response = Message(
        role="assistant",
        content=[ToolUseContent(type="tool_use", id="call-1", name="echo", input={"value": "hello"})],
    )
    second_response = Message(role="assistant", content=[TextContent(type="text", text="done")])
    provider = MockModelProvider(responses=[first_response, second_response])
    agent = Agent(
        model=Model(name="mock_model", provider=provider),
        prompt="base",
        tools=[EchoTool()],
    )

    await agent.run("start")

    assert agent.messages == [
        Message(role="user", content=[TextContent(type="text", text="start")]),
        first_response,
        Message(
            role="tool",
            content=[ToolResultContent(type="tool_result", tool_use_id="call-1", content="echo:hello")],
        ),
        second_response,
    ]


@pytest.mark.asyncio
async def test_agent_stream_runs_tools_only_after_final_stream_snapshot():
    partial_response = Message(
        role="assistant",
        content=[TextContent(type="text", text="work")],
        streaming=True,
    )
    tool_response = Message(
        role="assistant",
        content=[
            TextContent(type="text", text="working"),
            ToolUseContent(
                type="tool_use",
                id="call-1",
                name="echo",
                input={"value": "hello"},
            ),
        ],
    )
    final_response = Message(
        role="assistant",
        content=[TextContent(type="text", text="done")],
    )

    events: list[str] = []
    provider = MockModelProvider(stream_responses=[[partial_response, tool_response], [final_response]])
    agent = Agent(
        model=Model(name="mock_model", provider=provider),
        prompt="You are a helpful assistant",
        tools=[ObservingEchoTool(events)],
    )

    results = []
    async for message in agent.stream("start"):
        results.append(message)
        events.append(f"yield:{message.content[0].text}")

    assert results == [partial_response, tool_response, final_response]
    assert events == ["yield:work", "yield:working", "tool:hello", "yield:done"]
    assert [message.role for message in agent.messages] == ["user", "assistant", "tool", "assistant"]
    assert agent.messages[1] == tool_response


@pytest.mark.asyncio
async def test_agent_runs_multiple_tools_concurrently_and_appends_results_in_order():
    first_response = Message(
        role="assistant",
        content=[
            ToolUseContent(type="tool_use", id="call-1", name="first", input={}),
            ToolUseContent(type="tool_use", id="call-2", name="second", input={}),
        ],
    )
    final_response = Message(
        role="assistant",
        content=[TextContent(type="text", text="done")],
    )

    provider = MockModelProvider(responses=[first_response, final_response])
    started_names: list[str] = []
    counter = {"count": 0}
    all_started = asyncio.Event()
    release_event = asyncio.Event()

    first_tool = CoordinatedTool(
        name="first",
        result="first-result",
        started_names=started_names,
        counter=counter,
        all_started=all_started,
        release_event=release_event,
        delay=0.05,
    )
    second_tool = CoordinatedTool(
        name="second",
        result="second-result",
        started_names=started_names,
        counter=counter,
        all_started=all_started,
        release_event=release_event,
        delay=0.0,
    )

    agent = Agent(
        model=Model(name="mock_model", provider=provider),
        prompt="You are a helpful assistant",
        tools=[first_tool, second_tool],
    )

    task = asyncio.create_task(agent.run("start"))
    await asyncio.wait_for(all_started.wait(), timeout=0.2)
    release_event.set()
    result = await asyncio.wait_for(task, timeout=0.3)

    assert result == final_response
    assert started_names == ["first", "second"]
    assert agent.messages[2] == Message(
        role="tool",
        content=[
            ToolResultContent(
                type="tool_result",
                tool_use_id="call-1",
                content="first-result",
            )
        ],
    )
    assert agent.messages[3] == Message(
        role="tool",
        content=[
            ToolResultContent(
                type="tool_result",
                tool_use_id="call-2",
                content="second-result",
            )
        ],
    )


@pytest.mark.asyncio
async def test_agent_converts_tool_failures_to_structured_tool_messages_and_continues():
    first_response = Message(
        role="assistant",
        content=[
            ToolUseContent(type="tool_use", id="call-1", name="explode", input={}),
        ],
    )
    final_response = Message(
        role="assistant",
        content=[TextContent(type="text", text="recovered")],
    )

    provider = MockModelProvider(responses=[first_response, final_response])
    agent = Agent(
        model=Model(name="mock_model", provider=provider),
        prompt="You are a helpful assistant",
        tools=[FailingTool()],
    )

    result = await agent.run("start")

    assert result == final_response
    assert len(provider.calls) == 2
    assert agent.messages[2].role == "tool"
    tool_result = agent.messages[2].content[0]
    assert isinstance(tool_result, ToolResultContent)
    assert tool_result.tool_use_id == "call-1"
    assert json.loads(tool_result.content) == {
        "ok": False,
        "summary": "boom",
        "error": "boom",
        "code": "EXECUTION_FAILED",
    }


@pytest.mark.asyncio
async def test_agent_converts_missing_tools_to_structured_tool_messages_and_continues():
    first_response = Message(
        role="assistant",
        content=[
            ToolUseContent(type="tool_use", id="call-1", name="missing_tool", input={}),
        ],
    )
    final_response = Message(
        role="assistant",
        content=[TextContent(type="text", text="handled")],
    )

    provider = MockModelProvider(responses=[first_response, final_response])
    agent = Agent(
        model=Model(name="mock_model", provider=provider),
        prompt="You are a helpful assistant",
        tools=[],
    )

    result = await agent.run("start")

    assert result == final_response
    assert len(provider.calls) == 2
    tool_result = agent.messages[2].content[0]
    assert isinstance(tool_result, ToolResultContent)
    assert json.loads(tool_result.content) == {
        "ok": False,
        "summary": "Tool not found: missing_tool",
        "error": "Tool not found: missing_tool",
        "code": "TOOL_NOT_FOUND",
    }


@pytest.mark.asyncio
async def test_agent_converts_invalid_tool_input_to_structured_tool_messages_and_continues():
    first_response = Message(
        role="assistant",
        content=[
            ToolUseContent(type="tool_use", id="call-1", name="echo", input={"value": 123}),
        ],
    )
    final_response = Message(
        role="assistant",
        content=[TextContent(type="text", text="handled")],
    )

    provider = MockModelProvider(responses=[first_response, final_response])
    agent = Agent(
        model=Model(name="mock_model", provider=provider),
        prompt="You are a helpful assistant",
        tools=[EchoTool()],
    )

    result = await agent.run("start")

    assert result == final_response
    tool_result = agent.messages[2].content[0]
    assert isinstance(tool_result, ToolResultContent)
    assert json.loads(tool_result.content) == {
        "ok": False,
        "summary": "input.value must be a string",
        "error": "input.value must be a string",
        "code": "INVALID_INPUT",
    }


@pytest.mark.asyncio
async def test_agent_formats_structured_tool_success_results_as_json():
    first_response = Message(
        role="assistant",
        content=[
            ToolUseContent(type="tool_use", id="call-1", name="structured_echo", input={"value": "hello"}),
        ],
    )
    final_response = Message(
        role="assistant",
        content=[TextContent(type="text", text="done")],
    )

    provider = MockModelProvider(responses=[first_response, final_response])
    agent = Agent(
        model=Model(name="mock_model", provider=provider),
        prompt="You are a helpful assistant",
        tools=[StructuredEchoTool()],
    )

    result = await agent.run("start")

    assert result == final_response
    tool_result = agent.messages[2].content[0]
    assert isinstance(tool_result, ToolResultContent)
    assert json.loads(tool_result.content) == {
        "ok": True,
        "summary": "echoed value",
        "data": {"value": "hello"},
    }


@pytest.mark.asyncio
async def test_agent_raises_when_stream_turn_produces_no_messages():
    provider = MockModelProvider(stream_responses=[[]])
    agent = Agent(
        model=Model(name="mock_model", provider=provider),
        prompt="You are a helpful assistant",
    )

    with pytest.raises(RuntimeError, match="produced no assistant message"):
        await agent.run("start")

    assert agent.messages == [
        Message(role="user", content=[TextContent(type="text", text="start")]),
    ]


@pytest.mark.asyncio
async def test_agent_stops_when_max_steps_reached():
    looping_response = Message(
        role="assistant",
        content=[
            ToolUseContent(type="tool_use", id="call-1", name="echo", input={"value": "loop"}),
        ],
    )

    provider = MockModelProvider(
        stream_responses=[[looping_response], [looping_response], [looping_response]]
    )
    agent = Agent(
        model=Model(name="mock_model", provider=provider),
        prompt="You are a helpful assistant",
        tools=[EchoTool()],
        max_steps=2,
    )

    with pytest.raises(RuntimeError, match="Maximum number of steps"):
        await agent.run("start")

    assert len(provider.calls) == 2


@pytest.mark.asyncio
async def test_agent_abort_interrupts_active_stream():
    started = asyncio.Event()
    release = asyncio.Event()
    agent = Agent(
        model=Model(name="blocking_model", provider=BlockingStreamProvider(started, release)),
        prompt="You are a helpful assistant",
    )

    async def consume_stream() -> None:
        async for _message in agent.stream("start"):
            pass

    task = asyncio.create_task(consume_stream())
    await asyncio.wait_for(started.wait(), timeout=0.2)
    agent.abort()
    release.set()

    with pytest.raises(RuntimeError, match="aborted"):
        await asyncio.wait_for(task, timeout=0.2)


@pytest.mark.asyncio
async def test_agent_can_run_again_after_abort():
    started = asyncio.Event()
    release = asyncio.Event()
    agent = Agent(
        model=Model(name="blocking_model", provider=BlockingStreamProvider(started, release)),
        prompt="You are a helpful assistant",
    )

    async def consume_stream() -> None:
        async for _message in agent.stream("start"):
            pass

    task = asyncio.create_task(consume_stream())
    await asyncio.wait_for(started.wait(), timeout=0.2)
    agent.abort()
    release.set()

    with pytest.raises(RuntimeError, match="aborted"):
        await asyncio.wait_for(task, timeout=0.2)

    provider = MockModelProvider(
        stream_responses=[[Message(role="assistant", content=[TextContent(type="text", text="done")])]]
    )
    agent.model = Model(name="mock_model", provider=provider)

    result = await agent.run("retry")

    assert result == Message(role="assistant", content=[TextContent(type="text", text="done")])
    assert agent.messages[-1] == result


@pytest.mark.asyncio
async def test_agent_events_emit_progress_message_and_tool_lifecycle_in_order():
    partial_response = Message(
        role="assistant",
        content=[TextContent(type="text", text="Hel")],
        streaming=True,
    )
    first_response = Message(
        role="assistant",
        content=[
            TextContent(type="text", text="Hello") ,
            ToolUseContent(
                type="tool_use",
                id="call-1",
                name="echo",
                input={"value": "hello"},
            ),
        ],
    )
    final_response = Message(
        role="assistant",
        content=[TextContent(type="text", text="done")],
    )

    provider = MockModelProvider(stream_responses=[[partial_response, first_response], [final_response]])
    agent = Agent(
        model=Model(name="mock_model", provider=provider),
        prompt="You are a helpful assistant",
        tools=[EchoTool()],
    )

    events = []
    async for event in agent.events("start"):
        events.append(event)

    assert events == [
        AgentProgressEvent(
            type="progress",
            phase="thinking",
            snapshot=partial_response,
        ),
        AgentMessageEvent(type="message", message=first_response),
        AgentProgressEvent(
            type="progress",
            phase="tool",
            tool_name="echo",
            tool_use_id="call-1",
            status="started",
        ),
        AgentToolEvent(
            type="tool",
            status="started",
            tool_use=ToolUseContent(
                type="tool_use",
                id="call-1",
                name="echo",
                input={"value": "hello"},
            ),
        ),
        AgentProgressEvent(
            type="progress",
            phase="tool",
            tool_name="echo",
            tool_use_id="call-1",
            status="completed",
        ),
        AgentToolEvent(
            type="tool",
            status="completed",
            tool_use=ToolUseContent(
                type="tool_use",
                id="call-1",
                name="echo",
                input={"value": "hello"},
            ),
            result_message=Message(
                role="tool",
                content=[
                    ToolResultContent(
                        type="tool_result",
                        tool_use_id="call-1",
                        content="echo:hello",
                    )
                ],
            ),
        ),
        AgentMessageEvent(
            type="message",
            message=Message(
                role="tool",
                content=[
                    ToolResultContent(
                        type="tool_result",
                        tool_use_id="call-1",
                        content="echo:hello",
                    )
                ],
            ),
        ),
        AgentMessageEvent(type="message", message=final_response),
    ]
    assert agent.messages == [
        Message(role="user", content=[TextContent(type="text", text="start")]),
        first_response,
        Message(
            role="tool",
            content=[
                ToolResultContent(
                    type="tool_result",
                    tool_use_id="call-1",
                    content="echo:hello",
                )
            ],
        ),
        final_response,
    ]


@pytest.mark.asyncio
async def test_agent_middleware_runs_in_order_and_updates_model_context():
    final_response = Message(
        role="assistant",
        content=[TextContent(type="text", text="done")],
    )
    calls: list[str] = []
    provider = MockModelProvider(responses=[final_response])
    agent = Agent(
        model=Model(name="mock_model", provider=provider),
        prompt="base",
        middlewares=[RecordingMiddleware(calls)],
    )

    result = await agent.run("start")

    assert result == final_response
    assert provider.calls[0].prompt == "base [run] [step-1] [model]"
    assert calls == [
        "before_agent_run:base",
        "before_agent_step:1:base [run]",
        "before_model:1:base [run] [step-1]",
        "after_model:1",
        "after_agent_step:1",
        "after_agent_run",
    ]


@pytest.mark.asyncio
async def test_history_patch_is_bridged_back_into_authoritative_conversation_context() -> None:
    preload = Message(role="user", content=[TextContent(type="text", text="Repo policy")])
    final_response = Message(role="assistant", content=[TextContent(type="text", text="done")])
    provider = MockModelProvider(responses=[final_response])
    agent = Agent(
        model=Model(name="mock_model", provider=provider),
        prompt="base",
        messages=[preload],
        middlewares=[HistoryRewritingMiddleware()],
    )

    result = await agent.run("start")

    assert result == final_response
    assert provider.calls[0].messages == [
        preload,
        Message(role="assistant", content=[TextContent(type="text", text="middleware rewrite")]),
    ]
    assert agent.messages == [
        preload,
        Message(role="assistant", content=[TextContent(type="text", text="middleware rewrite")]),
        final_response,
    ]


@pytest.mark.asyncio
async def test_agent_after_model_can_replace_tool_use_before_extraction():
    first_response = Message(
        role="assistant",
        content=[
            ToolUseContent(
                type="tool_use",
                id="call-original",
                name="echo",
                input={"value": "original"},
            )
        ],
    )
    final_response = Message(
        role="assistant",
        content=[TextContent(type="text", text="done")],
    )
    provider = MockModelProvider(responses=[first_response, final_response])
    agent = Agent(
        model=Model(name="mock_model", provider=provider),
        prompt="base",
        tools=[EchoTool()],
        middlewares=[RewritingMiddleware()],
    )

    result = await agent.run("start")

    assert result == final_response
    assert agent.messages[1] == Message(
        role="assistant",
        content=[
            ToolUseContent(
                type="tool_use",
                id="call-rewritten",
                name="echo",
                input={"value": "rewritten"},
            )
        ],
    )
    assert agent.messages[2] == Message(
        role="tool",
        content=[
            ToolResultContent(
                type="tool_result",
                tool_use_id="call-rewritten",
                content="after-tool-use",
            )
        ],
    )


@pytest.mark.asyncio
async def test_agent_before_tool_use_can_skip_tool_execution():
    first_response = Message(
        role="assistant",
        content=[
            ToolUseContent(
                type="tool_use",
                id="call-skip",
                name="skip_me",
                input={"value": "ignored"},
            )
        ],
    )
    final_response = Message(
        role="assistant",
        content=[TextContent(type="text", text="done")],
    )
    provider = MockModelProvider(responses=[first_response, final_response])
    tool_events: list[str] = []
    agent = Agent(
        model=Model(name="mock_model", provider=provider),
        prompt="base",
        tools=[ObservingEchoTool(tool_events)],
        middlewares=[RewritingMiddleware(tool_events)],
    )

    result = await agent.run("start")

    assert result == final_response
    assert tool_events == ["before_tool_use:skip_me:{'value': 'ignored'}", "after_tool_use:skip_me"]
    assert agent.messages[2] == Message(
        role="tool",
        content=[
            ToolResultContent(
                type="tool_result",
                tool_use_id="call-skip",
                content="after-tool-use",
            )
        ],
    )


@pytest.mark.asyncio
async def test_agent_before_tool_use_can_rewrite_input_before_invocation():
    first_response = Message(
        role="assistant",
        content=[
            ToolUseContent(
                type="tool_use",
                id="call-rewrite",
                name="echo",
                input={"value": "original"},
            )
        ],
    )
    final_response = Message(
        role="assistant",
        content=[TextContent(type="text", text="done")],
    )
    tool_events: list[str] = []
    provider = MockModelProvider(responses=[first_response, final_response])
    agent = Agent(
        model=Model(name="mock_model", provider=provider),
        prompt="base",
        tools=[ObservingEchoTool(tool_events)],
        middlewares=[RewritingMiddleware(tool_events)],
    )

    result = await agent.run("start")

    assert result == final_response
    assert tool_events == [
        "before_tool_use:echo:{'value': 'original'}",
        "tool:middleware-updated",
        "after_tool_use:echo",
    ]
    assert agent.messages[2] == Message(
        role="tool",
        content=[
            ToolResultContent(
                type="tool_result",
                tool_use_id="call-rewrite",
                content="after-tool-use",
            )
        ],
    )


@pytest.mark.asyncio
async def test_agent_abort_is_noop_when_idle():
    agent = Agent(
        model=Model(name="mock_model", provider=MockModelProvider()),
        prompt="You are a helpful assistant",
    )

    agent.abort()
