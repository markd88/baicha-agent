import asyncio

import pytest

from agent.approvals.approval_manager import ApprovalManager
from foundation.messages import ToolUseContent


def make_tool_use(tool_id: str, name: str) -> ToolUseContent:
    return ToolUseContent(type="tool_use", id=tool_id, name=name, input={})


@pytest.mark.asyncio
async def test_approval_manager_resolves_single_request() -> None:
    manager = ApprovalManager()
    seen: list[str | None] = []
    manager.subscribe(lambda request: seen.append(None if request is None else request.tool_use.name))

    pending = asyncio.create_task(manager.ask_user(make_tool_use("tool-1", "bash")))
    await asyncio.sleep(0)
    manager.respond("allow_once")

    assert await pending == "allow_once"
    assert seen == [None, "bash", None]


@pytest.mark.asyncio
async def test_approval_manager_serializes_multiple_requests() -> None:
    manager = ApprovalManager()
    seen: list[str | None] = []
    manager.subscribe(lambda request: seen.append(None if request is None else request.tool_use.id))

    first = asyncio.create_task(manager.ask_user(make_tool_use("tool-1", "bash")))
    second = asyncio.create_task(manager.ask_user(make_tool_use("tool-2", "write_file")))
    await asyncio.sleep(0)

    manager.respond("deny")
    assert await first == "deny"
    await asyncio.sleep(0)
    manager.respond("allow_always_project")

    assert await second == "allow_always_project"
    assert seen == [None, "tool-1", "tool-2", None]
