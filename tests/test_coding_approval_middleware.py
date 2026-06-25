from pathlib import Path
from types import SimpleNamespace

import pytest

from agent.agent_middleware import AgentRunContext, BeforeToolUseResult, ToolUseHookContext
from coding.permissions.coding_approval_middleware import create_coding_approval_middleware
from foundation.messages import Message, TextContent, ToolResultContent, ToolUseContent


class StubPersistence:
    def __init__(self, allowed: set[str] | None = None):
        self.allowed = allowed or set()
        self.persisted: list[tuple[str, str]] = []

    async def load_allow_list(self, cwd: str) -> set[str]:
        return set(self.allowed)

    async def persist_allowed_tool(self, cwd: str, tool_name: str) -> None:
        self.allowed.add(tool_name)
        self.persisted.append((cwd, tool_name))


def make_context(tool_use: ToolUseContent) -> ToolUseHookContext:
    run_context = AgentRunContext(
        agent=SimpleNamespace(prompt="prompt", messages=[], tools=[], requested_skill_name=None),
        user_message=Message(role="user", content=[TextContent(type="text", text="start")]),
        base_prompt="prompt",
        history=[],
        tools=[],
        cancel_event=None,
    )
    return ToolUseHookContext(run_context=run_context, tool_use=tool_use, step_index=1)


@pytest.mark.asyncio
async def test_middleware_bypasses_non_protected_tool(tmp_path: Path) -> None:
    asked: list[str] = []

    async def ask_user(tool_use: ToolUseContent) -> str:
        asked.append(tool_use.name)
        return "deny"

    middleware = create_coding_approval_middleware(
        cwd=str(tmp_path),
        ask_user=ask_user,
    )
    result = await middleware.before_tool_use(
        make_context(ToolUseContent(type="tool_use", id="tool-1", name="read_file", input={}))
    )

    assert result is None
    assert asked == []


@pytest.mark.asyncio
async def test_middleware_denies_protected_tool_with_tool_result_message(tmp_path: Path) -> None:
    async def ask_user(tool_use: ToolUseContent) -> str:
        return "deny"

    middleware = create_coding_approval_middleware(
        cwd=str(tmp_path),
        ask_user=ask_user,
        approval_persistence=StubPersistence(),
    )
    result = await middleware.before_tool_use(
        make_context(ToolUseContent(type="tool_use", id="tool-1", name="bash", input={}))
    )

    assert isinstance(result, BeforeToolUseResult)
    assert result.skip is True
    assert result.result_message.role == "tool"
    block = result.result_message.content[0]
    assert isinstance(block, ToolResultContent)
    assert block.tool_use_id == "tool-1"
    assert "User denied execution of tool: bash" in block.content


@pytest.mark.asyncio
async def test_middleware_allows_once_without_persistence(tmp_path: Path) -> None:
    persistence = StubPersistence()

    async def ask_user(tool_use: ToolUseContent) -> str:
        return "allow_once"

    middleware = create_coding_approval_middleware(
        cwd=str(tmp_path),
        ask_user=ask_user,
        approval_persistence=persistence,
    )
    result = await middleware.before_tool_use(
        make_context(ToolUseContent(type="tool_use", id="tool-1", name="bash", input={}))
    )

    assert result is None
    assert persistence.persisted == []


@pytest.mark.asyncio
async def test_middleware_persists_project_allow_and_skips_future_prompts(tmp_path: Path) -> None:
    asked: list[str] = []
    persistence = StubPersistence()

    async def ask_user(tool_use: ToolUseContent) -> str:
        asked.append(tool_use.name)
        return "allow_always_project"

    middleware = create_coding_approval_middleware(
        cwd=str(tmp_path),
        ask_user=ask_user,
        approval_persistence=persistence,
    )
    tool_use = ToolUseContent(type="tool_use", id="tool-1", name="bash", input={})

    first = await middleware.before_tool_use(make_context(tool_use))
    second = await middleware.before_tool_use(make_context(tool_use))

    assert first is None
    assert second is None
    assert asked == ["bash"]
    assert persistence.persisted == [(str(tmp_path), "bash")]
