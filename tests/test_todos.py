from pathlib import Path

import pytest

from agent.agent import Agent
from agent.todos.todos import create_todo_system
from foundation.messages import Message, TextContent, ToolUseContent
from foundation.mock_model_provider import MockModelProvider
from foundation.model import Model


class NoopTool:
    name = "noop"
    description = "Return a fixed value"
    input_schema = {
        "type": "object",
        "properties": {
            "value": {"type": "string"},
        },
        "required": ["value"],
    }

    async def invoke(self, tool_input: dict[str, str]) -> str:
        return f"noop:{tool_input['value']}"


@pytest.mark.asyncio
async def test_todo_write_replaces_store_when_merge_false():
    system = create_todo_system()

    first = await system.tool.invoke(
        {
            "todos": [
                {"id": "1", "content": "First", "status": "pending"},
                {"id": "2", "content": "Second", "status": "completed"},
            ],
            "merge": False,
        }
    )
    second = await system.tool.invoke(
        {
            "todos": [
                {"id": "3", "content": "Replacement", "status": "in_progress"},
            ],
            "merge": False,
        }
    )

    assert first["ok"] is True
    assert second == {
        "ok": True,
        "summary": "Todo list updated. 1 items: 1 in_progress.",
        "data": {
            "todos": [
                {"id": "3", "content": "Replacement", "status": "in_progress"},
            ]
        },
    }


@pytest.mark.asyncio
async def test_todo_write_merges_by_id_and_appends_new_items():
    system = create_todo_system()

    await system.tool.invoke(
        {
            "todos": [
                {"id": "1", "content": "First", "status": "pending"},
                {"id": "2", "content": "Second", "status": "pending"},
            ],
            "merge": False,
        }
    )
    result = await system.tool.invoke(
        {
            "todos": [
                {"id": "2", "content": "Second updated", "status": "completed"},
                {"id": "3", "content": "Third", "status": "cancelled"},
            ],
            "merge": True,
        }
    )

    assert result == {
        "ok": True,
        "summary": "Todo list updated. 3 items: 1 pending, 1 completed, 1 cancelled.",
        "data": {
            "todos": [
                {"id": "1", "content": "First", "status": "pending"},
                {"id": "2", "content": "Second updated", "status": "completed"},
                {"id": "3", "content": "Third", "status": "cancelled"},
            ]
        },
    }


@pytest.mark.asyncio
async def test_todo_write_keeps_single_in_progress_as_guidance_only():
    system = create_todo_system()

    result = await system.tool.invoke(
        {
            "todos": [
                {"id": "1", "content": "First", "status": "in_progress"},
                {"id": "2", "content": "Second", "status": "in_progress"},
            ],
            "merge": False,
        }
    )

    assert "Only ONE task should be in_progress at any time" in system.tool.description
    assert result["ok"] is True
    assert result["summary"] == "Todo list updated. 2 items: 2 in_progress."


@pytest.mark.asyncio
async def test_todo_middleware_injects_reminder_after_threshold():
    todo_system = create_todo_system()
    provider = MockModelProvider(
        responses=[
            Message(
                role="assistant",
                content=[
                    ToolUseContent(
                        type="tool_use",
                        id="call-todo",
                        name="todo_write",
                        input={
                            "todos": [
                                {"id": "1", "content": "Track work", "status": "pending"},
                            ],
                            "merge": False,
                        },
                    )
                ],
            ),
            *[
                Message(
                    role="assistant",
                    content=[
                        ToolUseContent(
                            type="tool_use",
                            id=f"call-noop-{index}",
                            name="noop",
                            input={"value": str(index)},
                        )
                    ],
                )
                for index in range(1, 10)
            ],
            Message(role="assistant", content=[TextContent(type="text", text="done")]),
        ]
    )
    agent = Agent(
        model=Model(name="mock_model", provider=provider),
        prompt="base",
        tools=[todo_system.tool, NoopTool()],
        middlewares=[todo_system.middleware],
        max_steps=20,
    )

    result = await agent.run("start")

    assert result == Message(role="assistant", content=[TextContent(type="text", text="done")])
    assert "<todo_reminder>" not in provider.calls[1].prompt
    assert "<todo_reminder>" in provider.calls[10].prompt
    assert "1. [pending] Track work" in provider.calls[10].prompt


@pytest.mark.asyncio
async def test_todo_write_rejects_invalid_status():
    system = create_todo_system()

    with pytest.raises(ValueError, match="must include `status`"):
        await system.tool.invoke(
            {
                "todos": [
                    {"id": "1", "content": "Bad", "status": "working"},
                ],
                "merge": False,
            }
        )
