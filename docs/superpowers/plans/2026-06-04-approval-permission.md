# Approval / Permission Module Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a Helixent-style approval layer that intercepts risky coding tools, asks the host for approval, persists project-wide allows by tool name, and wires the behavior into `create_coding_agent(...)`.

**Architecture:** Add a focused `coding/permissions/` package with five pieces: approval decision types, required-approval tool list, file-backed allowlist persistence, an approval request queue, and a `before_tool_use` middleware. Keep the first version thin and tool-name based so it matches the reference repo and fits the current Python agent contracts.

**Tech Stack:** Python 3.13, `asyncio`, `pathlib`, JSON file persistence, `pytest`, existing agent middleware/message/tool abstractions.

---

## File Structure

### New files

- `coding/permissions/__init__.py` — re-export the approval package surface used by the coding agent and tests.
- `coding/permissions/approval_types.py` — define the `ApprovalDecision` type alias.
- `coding/permissions/requires_approval.py` — define the default protected tool-name set and helper.
- `coding/permissions/approval_persistence.py` — define the persistence protocol and default file-backed implementation.
- `coding/permissions/approval_manager.py` — define `ApprovalRequest` and `ApprovalManager` queue behavior.
- `coding/permissions/coding_approval_middleware.py` — define approval callback typing and the `before_tool_use` approval middleware.
- `tests/test_approval_persistence.py` — verify allowlist file loading and persistence behavior.
- `tests/test_approval_manager.py` — verify queued approval request behavior.
- `tests/test_coding_approval_middleware.py` — verify approval interception, deny/allow paths, and persistence interaction.

### Modified files

- `coding/agents/coding_agent.py` — add approval dependencies and install approval middleware when an approval callback is provided.
- `HELIXENT_REPLICA_TODO.md` — mark approval and coding-agent approval wiring items complete after tests pass.
- `tests/test_coding_agent.py` — extend factory tests to cover approval middleware wiring.

---

### Task 1: Add permission package skeleton and constant definitions

**Files:**
- Create: `coding/permissions/__init__.py`
- Create: `coding/permissions/approval_types.py`
- Create: `coding/permissions/requires_approval.py`
- Create: `tests/test_approval_persistence.py`

- [ ] **Step 1: Write the failing tests for approval type and protected tool set**

```python
from coding.permissions.approval_types import ApprovalDecision
from coding.permissions.requires_approval import (
    CODING_TOOLS_REQUIRING_APPROVAL,
    requires_approval,
)


def test_approval_decision_accepts_expected_literals() -> None:
    deny: ApprovalDecision = "deny"
    allow_once: ApprovalDecision = "allow_once"
    allow_always_project: ApprovalDecision = "allow_always_project"

    assert (deny, allow_once, allow_always_project) == (
        "deny",
        "allow_once",
        "allow_always_project",
    )


def test_requires_approval_matches_default_protected_tool_names() -> None:
    assert CODING_TOOLS_REQUIRING_APPROVAL == {
        "bash",
        "write_file",
        "str_replace",
        "apply_patch",
        "mkdir",
        "move_path",
    }
    assert requires_approval("bash") is True
    assert requires_approval("read_file") is False
```

- [ ] **Step 2: Run the test to verify the imports fail before implementation**

Run: `uv run pytest tests/test_approval_persistence.py::test_approval_decision_accepts_expected_literals tests/test_approval_persistence.py::test_requires_approval_matches_default_protected_tool_names -v`

Expected: FAIL with `ModuleNotFoundError: No module named 'coding.permissions'`.

- [ ] **Step 3: Add the minimal permission package skeleton**

```python
# coding/permissions/approval_types.py
from typing import Literal, TypeAlias

ApprovalDecision: TypeAlias = Literal[
    "deny",
    "allow_once",
    "allow_always_project",
]
```

```python
# coding/permissions/requires_approval.py
CODING_TOOLS_REQUIRING_APPROVAL: set[str] = {
    "bash",
    "write_file",
    "str_replace",
    "apply_patch",
    "mkdir",
    "move_path",
}


def requires_approval(tool_name: str) -> bool:
    return tool_name in CODING_TOOLS_REQUIRING_APPROVAL
```

```python
# coding/permissions/__init__.py
from .approval_types import ApprovalDecision
from .requires_approval import CODING_TOOLS_REQUIRING_APPROVAL, requires_approval

__all__ = [
    "ApprovalDecision",
    "CODING_TOOLS_REQUIRING_APPROVAL",
    "requires_approval",
]
```

- [ ] **Step 4: Run the tests to verify the skeleton passes**

Run: `uv run pytest tests/test_approval_persistence.py::test_approval_decision_accepts_expected_literals tests/test_approval_persistence.py::test_requires_approval_matches_default_protected_tool_names -v`

Expected: PASS for both tests.

- [ ] **Step 5: Commit the skeleton**

```bash
git add coding/permissions/__init__.py coding/permissions/approval_types.py coding/permissions/requires_approval.py tests/test_approval_persistence.py
git commit -m "feat: add approval type and protected tool set"
```

### Task 2: Implement file-backed approval persistence

**Files:**
- Modify: `coding/permissions/approval_persistence.py`
- Modify: `coding/permissions/__init__.py`
- Modify: `tests/test_approval_persistence.py`

- [ ] **Step 1: Write the failing persistence tests**

```python
import json
from pathlib import Path

import pytest

from coding.permissions.approval_persistence import FileApprovalPersistence


@pytest.mark.asyncio
async def test_file_approval_persistence_loads_empty_set_when_file_missing(tmp_path: Path) -> None:
    persistence = FileApprovalPersistence()

    assert await persistence.load_allow_list(str(tmp_path)) == set()


@pytest.mark.asyncio
async def test_file_approval_persistence_persists_allowed_tool_names(tmp_path: Path) -> None:
    persistence = FileApprovalPersistence()

    await persistence.persist_allowed_tool(str(tmp_path), "bash")
    await persistence.persist_allowed_tool(str(tmp_path), "write_file")
    await persistence.persist_allowed_tool(str(tmp_path), "bash")

    assert await persistence.load_allow_list(str(tmp_path)) == {"bash", "write_file"}
    stored = json.loads((tmp_path / ".helixent_permissions.json").read_text())
    assert stored == {"allowed_tools": ["bash", "write_file"]}
```

- [ ] **Step 2: Run the persistence tests to verify they fail first**

Run: `uv run pytest tests/test_approval_persistence.py -v`

Expected: FAIL because `FileApprovalPersistence` does not exist yet.

- [ ] **Step 3: Implement the persistence protocol and file-backed implementation**

```python
# coding/permissions/approval_persistence.py
import json
from pathlib import Path
from typing import Protocol


class ApprovalPersistence(Protocol):
    async def load_allow_list(self, cwd: str) -> set[str]:
        ...

    async def persist_allowed_tool(self, cwd: str, tool_name: str) -> None:
        ...


class FileApprovalPersistence:
    def __init__(self, file_name: str = ".helixent_permissions.json"):
        self._file_name = file_name

    def _file_path(self, cwd: str) -> Path:
        return Path(cwd) / self._file_name

    async def load_allow_list(self, cwd: str) -> set[str]:
        path = self._file_path(cwd)
        if not path.is_file():
            return set()

        payload = json.loads(path.read_text())
        allowed_tools = payload.get("allowed_tools", [])
        if not isinstance(allowed_tools, list) or not all(isinstance(item, str) for item in allowed_tools):
            raise ValueError("approval persistence file must contain string list `allowed_tools`")
        return set(allowed_tools)

    async def persist_allowed_tool(self, cwd: str, tool_name: str) -> None:
        allowed_tools = await self.load_allow_list(cwd)
        allowed_tools.add(tool_name)
        payload = {"allowed_tools": sorted(allowed_tools)}
        self._file_path(cwd).write_text(json.dumps(payload, indent=2) + "\n")
```

```python
# coding/permissions/__init__.py
from .approval_persistence import ApprovalPersistence, FileApprovalPersistence
from .approval_types import ApprovalDecision
from .requires_approval import CODING_TOOLS_REQUIRING_APPROVAL, requires_approval

__all__ = [
    "ApprovalDecision",
    "ApprovalPersistence",
    "CODING_TOOLS_REQUIRING_APPROVAL",
    "FileApprovalPersistence",
    "requires_approval",
]
```

- [ ] **Step 4: Run the persistence tests to verify the implementation passes**

Run: `uv run pytest tests/test_approval_persistence.py -v`

Expected: PASS with two passing tests.

- [ ] **Step 5: Commit the persistence implementation**

```bash
git add coding/permissions/__init__.py coding/permissions/approval_persistence.py tests/test_approval_persistence.py
git commit -m "feat: add file-backed approval persistence"
```

### Task 3: Implement approval request queueing

**Files:**
- Create: `tests/test_approval_manager.py`
- Modify: `coding/permissions/approval_manager.py`
- Modify: `coding/permissions/__init__.py`

- [ ] **Step 1: Write the failing approval manager tests**

```python
import asyncio

import pytest

from coding.permissions.approval_manager import ApprovalManager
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
    assert seen == ["bash", None]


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
    assert seen == ["tool-1", "tool-2", None]
```

- [ ] **Step 2: Run the approval manager tests to verify they fail**

Run: `uv run pytest tests/test_approval_manager.py -v`

Expected: FAIL because `ApprovalManager` is not implemented yet.

- [ ] **Step 3: Implement the queue-based approval manager**

```python
# coding/permissions/approval_manager.py
import asyncio
from collections.abc import Callable
from dataclasses import dataclass

from foundation.messages import ToolUseContent

from .approval_types import ApprovalDecision


@dataclass
class ApprovalRequest:
    tool_use: ToolUseContent
    resolve: Callable[[ApprovalDecision], None]


class ApprovalManager:
    def __init__(self, max_queue_size: int = 20):
        self._max_queue_size = max_queue_size
        self._queue: list[ApprovalRequest] = []
        self._current_request: ApprovalRequest | None = None
        self._subscriber: Callable[[ApprovalRequest | None], None] | None = None

    async def ask_user(self, tool_use: ToolUseContent) -> ApprovalDecision:
        loop = asyncio.get_running_loop()
        future: asyncio.Future[ApprovalDecision] = loop.create_future()

        if len(self._queue) >= self._max_queue_size:
            future.set_result("deny")
            return await future

        self._queue.append(ApprovalRequest(tool_use=tool_use, resolve=future.set_result))
        self._process_queue()
        return await future

    def respond(self, decision: ApprovalDecision) -> None:
        if self._current_request is None:
            return
        self._current_request.resolve(decision)
        self._current_request = None
        self._process_queue()

    def subscribe(
        self,
        callback: Callable[[ApprovalRequest | None], None],
    ) -> Callable[[], None]:
        self._subscriber = callback
        self._process_queue()

        def unsubscribe() -> None:
            self._subscriber = None

        return unsubscribe

    def _process_queue(self) -> None:
        if self._current_request is not None:
            return
        if not self._queue:
            if self._subscriber is not None:
                self._subscriber(None)
            return

        self._current_request = self._queue.pop(0)
        if self._subscriber is not None:
            self._subscriber(self._current_request)
```

```python
# coding/permissions/__init__.py
from .approval_manager import ApprovalManager, ApprovalRequest
from .approval_persistence import ApprovalPersistence, FileApprovalPersistence
from .approval_types import ApprovalDecision
from .requires_approval import CODING_TOOLS_REQUIRING_APPROVAL, requires_approval

__all__ = [
    "ApprovalDecision",
    "ApprovalManager",
    "ApprovalPersistence",
    "ApprovalRequest",
    "CODING_TOOLS_REQUIRING_APPROVAL",
    "FileApprovalPersistence",
    "requires_approval",
]
```

- [ ] **Step 4: Run the approval manager tests to verify queue behavior passes**

Run: `uv run pytest tests/test_approval_manager.py -v`

Expected: PASS with two passing tests.

- [ ] **Step 5: Commit the approval manager**

```bash
git add coding/permissions/__init__.py coding/permissions/approval_manager.py tests/test_approval_manager.py
git commit -m "feat: add approval request queue"
```

### Task 4: Implement coding approval middleware

**Files:**
- Create: `tests/test_coding_approval_middleware.py`
- Modify: `coding/permissions/coding_approval_middleware.py`
- Modify: `coding/permissions/__init__.py`

- [ ] **Step 1: Write the failing middleware tests**

```python
from pathlib import Path

import pytest

from agent.agent_middleware import AfterToolUseHookContext, AgentContext, BeforeToolUseResult, ToolUseHookContext
from coding.permissions.coding_approval_middleware import create_coding_approval_middleware
from coding.permissions.approval_persistence import FileApprovalPersistence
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


def make_context(tmp_path: Path, tool_use: ToolUseContent) -> ToolUseHookContext:
    agent_context = AgentContext(
        agent=None,  # type: ignore[arg-type]
        user_message=Message(role="user", content=[TextContent(type="text", text="start")]),
        prompt="prompt",
        messages=[],
        tools=[],
        cancel_event=None,
    )
    return ToolUseHookContext(agent_context=agent_context, tool_use=tool_use, step_index=1)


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
        make_context(tmp_path, ToolUseContent(type="tool_use", id="tool-1", name="read_file", input={}))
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
        make_context(tmp_path, ToolUseContent(type="tool_use", id="tool-1", name="bash", input={}))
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
        make_context(tmp_path, ToolUseContent(type="tool_use", id="tool-1", name="bash", input={}))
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

    first = await middleware.before_tool_use(make_context(tmp_path, tool_use))
    second = await middleware.before_tool_use(make_context(tmp_path, tool_use))

    assert first is None
    assert second is None
    assert asked == ["bash"]
    assert persistence.persisted == [(str(tmp_path), "bash")]
```

- [ ] **Step 2: Run the middleware tests to verify they fail before implementation**

Run: `uv run pytest tests/test_coding_approval_middleware.py -v`

Expected: FAIL because `create_coding_approval_middleware` does not exist yet.

- [ ] **Step 3: Implement the approval middleware**

```python
# coding/permissions/coding_approval_middleware.py
from collections.abc import Awaitable, Callable

from agent.agent_middleware import BeforeToolUseResult
from foundation.messages import Message, ToolResultContent, ToolUseContent

from .approval_persistence import ApprovalPersistence
from .approval_types import ApprovalDecision
from .requires_approval import CODING_TOOLS_REQUIRING_APPROVAL

AskApprovalCallback = Callable[[ToolUseContent], Awaitable[ApprovalDecision]]


async def _empty_allow_list(_: str) -> set[str]:
    return set()


def _denied_result_message(tool_use: ToolUseContent) -> Message:
    return Message(
        role="tool",
        content=[
            ToolResultContent(
                type="tool_result",
                tool_use_id=tool_use.id,
                content=(
                    f"User denied execution of tool: {tool_use.name}. "
                    "You must either find an alternative approach or ask the user for clarification."
                ),
            )
        ],
    )


def create_coding_approval_middleware(
    *,
    cwd: str,
    ask_user: AskApprovalCallback,
    requires_approval: set[str] | None = None,
    approval_persistence: ApprovalPersistence | None = None,
) -> object:
    protected_tools = requires_approval or CODING_TOOLS_REQUIRING_APPROVAL
    load_allow_list = _empty_allow_list if approval_persistence is None else approval_persistence.load_allow_list
    persist_allowed_tool = None if approval_persistence is None else approval_persistence.persist_allowed_tool

    class CodingApprovalMiddleware:
        async def before_tool_use(self, context) -> BeforeToolUseResult | None:
            tool_use = context.tool_use
            if tool_use.name not in protected_tools:
                return None

            allowed = await load_allow_list(cwd)
            if tool_use.name in allowed:
                return None

            decision = await ask_user(tool_use)
            if decision == "deny":
                return BeforeToolUseResult(
                    skip=True,
                    result_message=_denied_result_message(tool_use),
                )
            if decision == "allow_always_project" and persist_allowed_tool is not None:
                await persist_allowed_tool(cwd, tool_use.name)
            return None

    return CodingApprovalMiddleware()
```

```python
# coding/permissions/__init__.py
from .approval_manager import ApprovalManager, ApprovalRequest
from .approval_persistence import ApprovalPersistence, FileApprovalPersistence
from .approval_types import ApprovalDecision
from .coding_approval_middleware import AskApprovalCallback, create_coding_approval_middleware
from .requires_approval import CODING_TOOLS_REQUIRING_APPROVAL, requires_approval

__all__ = [
    "ApprovalDecision",
    "ApprovalManager",
    "ApprovalPersistence",
    "ApprovalRequest",
    "AskApprovalCallback",
    "CODING_TOOLS_REQUIRING_APPROVAL",
    "FileApprovalPersistence",
    "create_coding_approval_middleware",
    "requires_approval",
]
```

- [ ] **Step 4: Run the middleware tests to verify deny/allow behavior passes**

Run: `uv run pytest tests/test_coding_approval_middleware.py -v`

Expected: PASS with four passing tests.

- [ ] **Step 5: Commit the middleware**

```bash
git add coding/permissions/__init__.py coding/permissions/coding_approval_middleware.py tests/test_coding_approval_middleware.py
git commit -m "feat: add coding approval middleware"
```

### Task 5: Wire approval into the coding agent factory

**Files:**
- Modify: `coding/agents/coding_agent.py`
- Modify: `tests/test_coding_agent.py`

- [ ] **Step 1: Write the failing coding agent factory tests for approval wiring**

```python
from coding.permissions import FileApprovalPersistence


def test_create_coding_agent_adds_approval_middleware_only_when_callback_is_present(tmp_path: Path):
    async def ask_approval(tool_use):
        return "allow_once"

    default_agent = create_coding_agent(model=build_model(), cwd=str(tmp_path))
    guarded_agent = create_coding_agent(
        model=build_model(),
        cwd=str(tmp_path),
        ask_tool_approval=ask_approval,
    )

    assert len(default_agent.middlewares) == 2
    assert len(guarded_agent.middlewares) == 3


def test_create_coding_agent_accepts_custom_approval_persistence(tmp_path: Path):
    async def ask_approval(tool_use):
        return "allow_once"

    persistence = FileApprovalPersistence(file_name=".custom_permissions.json")
    agent = create_coding_agent(
        model=build_model(),
        cwd=str(tmp_path),
        ask_tool_approval=ask_approval,
        approval_persistence=persistence,
    )

    assert len(agent.middlewares) == 3
```

- [ ] **Step 2: Run the coding agent tests to verify the new approval cases fail**

Run: `uv run pytest tests/test_coding_agent.py::test_create_coding_agent_adds_approval_middleware_only_when_callback_is_present tests/test_coding_agent.py::test_create_coding_agent_accepts_custom_approval_persistence -v`

Expected: FAIL because `create_coding_agent(...)` does not accept the new parameters yet.

- [ ] **Step 3: Extend the coding agent factory to install approval middleware**

```python
# add to coding/agents/coding_agent.py imports
from coding.permissions import (
    ApprovalPersistence,
    AskApprovalCallback,
    FileApprovalPersistence,
    create_coding_approval_middleware,
)
```

```python
# update create_coding_agent signature

def create_coding_agent(
    *,
    model: Model,
    cwd: str | None = None,
    skills_dirs: list[str] | None = None,
    ask_user_question: AskUserQuestionCallback | None = None,
    requested_skill_name: str | None = None,
    ask_tool_approval: AskApprovalCallback | None = None,
    approval_persistence: ApprovalPersistence | None = None,
) -> Agent:
```

```python
# add approval middleware wiring before Agent(...) is returned
    middlewares = [
        create_skills_middleware(resolved_skills_dirs),
        todo_system.middleware,
    ]
    if ask_tool_approval is not None:
        middlewares.append(
            create_coding_approval_middleware(
                cwd=str(cwd_path),
                ask_user=ask_tool_approval,
                approval_persistence=approval_persistence or FileApprovalPersistence(),
            )
        )
```

- [ ] **Step 4: Run the coding agent tests to verify approval wiring passes**

Run: `uv run pytest tests/test_coding_agent.py -v`

Expected: PASS with all existing coding agent tests plus the new approval tests.

- [ ] **Step 5: Commit the factory integration**

```bash
git add coding/agents/coding_agent.py tests/test_coding_agent.py
git commit -m "feat: wire approval into coding agent factory"
```

### Task 6: Run the focused approval suite and sync the project todo

**Files:**
- Modify: `HELIXENT_REPLICA_TODO.md`

- [ ] **Step 1: Update the project todo items after the implementation is complete**

```markdown
- [x] 设计 approval decision 类型
- [x] 设计 approval manager
- [x] 定义哪些工具需要确认
- [x] 在 middleware 中拦截工具调用
- [x] 支持 allowlist / 持久化
- [x] 支持 project-wide allow 的基础逻辑
```

```markdown
- [x] 装配 approval middleware
```

- [ ] **Step 2: Run the focused approval and factory test suite**

Run: `uv run pytest tests/test_approval_persistence.py tests/test_approval_manager.py tests/test_coding_approval_middleware.py tests/test_coding_agent.py -v`

Expected: PASS with all tests green.

- [ ] **Step 3: Run the broader regression suite for adjacent agent behavior**

Run: `uv run pytest tests/test_agent.py tests/test_skills.py tests/test_todos.py tests/test_tools.py -v`

Expected: PASS with all tests green.

- [ ] **Step 4: Commit the completed approval module**

```bash
git add HELIXENT_REPLICA_TODO.md
git commit -m "chore: mark approval module complete"
```

- [ ] **Step 5: Capture the final ship state**

Run: `git status --short`

Expected: no unexpected modified files beyond anything intentionally left out of the approval work.

---

## Self-Review Checklist

- Spec coverage: all items in `docs/superpowers/specs/2026-06-04-approval-permission-design.md` map to Tasks 1-6.
- Placeholder scan: no `TBD`, `TODO`, or hand-wavy “implement later” steps remain.
- Type consistency: `ApprovalDecision`, `ApprovalPersistence`, `AskApprovalCallback`, `create_coding_approval_middleware`, and `ask_tool_approval` stay consistent across tasks.
