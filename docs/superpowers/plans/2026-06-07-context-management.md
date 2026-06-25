# Context Management Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Introduce a shared `agent/`-owned context state and model-context assembly path so the runtime, not the product layer, defines how pinned preload messages, live conversation history, and tool traffic become model input.

**Architecture:** This pass adds a small shared `agent/context` module that describes context state and assembles model-ready messages with a simple trimming hook. The `Agent` runtime adopts that shared assembly path while preserving the existing middleware surface, and the current `baicha-code` / `cli` modules remain thin consumers that provide prompt and preload inputs without taking on context-assembly responsibility.

**Tech Stack:** Python 3.13, pytest, existing `agent` / `coding` / `cli` packages, current `foundation.messages` schema, current agent middleware/model flow.

---

## File Structure

- Create: `agent/context/__init__.py`
  - Re-export the shared context dataclasses and assembly helpers.
- Create: `agent/context/state.py`
  - Define the shared context state, entry categorization, assembly, and simple trimming hook.
- Create: `tests/test_agent_context.py`
  - Verify pinned-vs-dynamic separation and model-message assembly behavior directly.
- Modify: `agent/agent.py`
  - Build model input through the shared context state instead of passing raw `agent_context.messages` straight to the model.
- Modify: `agent/agent_middleware.py`
  - Add an optional `context_state` field to `AgentContext` so the shared runtime shape is visible to hooks without breaking the current patch protocol.
- Modify: `tests/test_agent.py`
  - Verify the runtime preserves pinned preload messages in model input and uses the shared trimming hook for later model calls.
- Verify with: `pytest tests/test_agent_context.py tests/test_agent.py tests/test_coding_agent.py tests/test_coding_interactive.py tests/test_cli_interactive.py -v`
  - Confirms the shared runtime owns context assembly while the baicha-code and CLI integration paths still behave correctly.

### Task 1: Add a shared `agent/context` state and assembly module

**Files:**
- Create: `agent/context/__init__.py`
- Create: `agent/context/state.py`
- Create: `tests/test_agent_context.py`

- [ ] **Step 1: Write the failing context-state tests**

```python
# tests/test_agent_context.py
from agent.context import ContextEntry, ContextState, assemble_context_messages, build_context_state
from foundation.messages import Message, TextContent, ToolResultContent


def text_message(role: str, text: str) -> Message:
    return Message(role=role, content=[TextContent(type="text", text=text)])


def tool_message(tool_use_id: str, content: str) -> Message:
    return Message(
        role="tool",
        content=[
            ToolResultContent(
                type="tool_result",
                tool_use_id=tool_use_id,
                content=content,
            )
        ],
    )


def test_build_context_state_separates_pinned_conversation_and_tool_entries() -> None:
    preload = text_message("user", "Repo policy")
    user_message = text_message("user", "hello")
    assistant_message = text_message("assistant", "working")
    tool_result = tool_message("call-1", "ok")

    state = build_context_state(
        prompt="base prompt",
        pinned_messages=[preload],
        messages=[user_message, assistant_message, tool_result],
    )

    assert state == ContextState(
        prompt="base prompt",
        pinned_messages=[preload],
        entries=[
            ContextEntry(kind="conversation", message=user_message),
            ContextEntry(kind="conversation", message=assistant_message),
            ContextEntry(kind="tool", message=tool_result),
        ],
        max_dynamic_messages=None,
    )


def test_assemble_context_messages_keeps_pinned_messages_and_trims_dynamic_suffix() -> None:
    preload = text_message("user", "Repo policy")
    first_user = text_message("user", "one")
    first_reply = text_message("assistant", "two")
    tool_result = tool_message("call-1", "ok")

    state = build_context_state(
        prompt="base prompt",
        pinned_messages=[preload],
        messages=[first_user, first_reply, tool_result],
        max_dynamic_messages=2,
    )

    assert assemble_context_messages(state) == [preload, first_reply, tool_result]
```

- [ ] **Step 2: Run the new shared-context tests and verify they fail because the module does not exist yet**

Run: `pytest tests/test_agent_context.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'agent.context'`

- [ ] **Step 3: Implement the shared context state and assembly helpers**

```python
# agent/context/state.py
from dataclasses import dataclass, field
from typing import Literal

from foundation.messages import Message

ContextEntryKind = Literal["conversation", "tool"]


@dataclass(frozen=True)
class ContextEntry:
    kind: ContextEntryKind
    message: Message


@dataclass(frozen=True)
class ContextState:
    prompt: str
    pinned_messages: list[Message]
    entries: list[ContextEntry] = field(default_factory=list)
    max_dynamic_messages: int | None = None


def build_context_state(
    *,
    prompt: str,
    pinned_messages: list[Message] | None = None,
    messages: list[Message] | None = None,
    max_dynamic_messages: int | None = None,
) -> ContextState:
    return ContextState(
        prompt=prompt,
        pinned_messages=list(pinned_messages or []),
        entries=[ContextEntry(kind=_entry_kind(message), message=message) for message in (messages or [])],
        max_dynamic_messages=max_dynamic_messages,
    )


def assemble_context_messages(state: ContextState) -> list[Message]:
    entries = _trim_entries(state.entries, state.max_dynamic_messages)
    return [*state.pinned_messages, *(entry.message for entry in entries)]


def _trim_entries(entries: list[ContextEntry], max_dynamic_messages: int | None) -> list[ContextEntry]:
    if max_dynamic_messages is None or max_dynamic_messages < 0:
        return entries
    if max_dynamic_messages == 0:
        return []
    if len(entries) <= max_dynamic_messages:
        return entries
    return entries[-max_dynamic_messages:]


def _entry_kind(message: Message) -> ContextEntryKind:
    if message.role == "tool":
        return "tool"
    return "conversation"
```

```python
# agent/context/__init__.py
from .state import ContextEntry, ContextEntryKind, ContextState, assemble_context_messages, build_context_state

__all__ = [
    "ContextEntry",
    "ContextEntryKind",
    "ContextState",
    "assemble_context_messages",
    "build_context_state",
]
```

- [ ] **Step 4: Run the shared-context tests and verify the new module passes**

Run: `pytest tests/test_agent_context.py -v`
Expected: PASS with pinned-message separation and suffix trimming covered directly

- [ ] **Step 5: Commit the shared context primitives**

```bash
git add agent/context tests/test_agent_context.py
git commit -m "$(cat <<'EOF'
feat: add shared context state primitives

Introduce a shared agent-owned context state and model-message assembly helper so later runtime work can build on explicit context boundaries instead of ad hoc message lists.

Co-Authored-By: Claude Opus 4.7 <noreply@anthropic.com>
EOF
)"
```

### Task 2: Route the `Agent` runtime through the shared context assembly path

**Files:**
- Modify: `agent/agent.py`
- Modify: `agent/agent_middleware.py`
- Modify: `tests/test_agent.py`

- [ ] **Step 1: Write the failing runtime integration tests**

```python
# tests/test_agent.py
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
```

- [ ] **Step 2: Run the focused runtime tests and verify they fail before the agent adopts the shared context path**

Run: `pytest tests/test_agent.py::test_agent_preserves_pinned_messages_in_model_context tests/test_agent.py::test_agent_uses_shared_context_trimming_for_model_messages -v`
Expected: FAIL because `Agent` does not yet accept `max_context_messages` and does not build model input through the shared context module

- [ ] **Step 3: Update the runtime and middleware types to use the shared context state at model-call time**

```python
# agent/agent_middleware.py
import asyncio
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Protocol

from agent.skills.types import SkillDefinition
from foundation.messages import Message, ToolUseContent
from foundation.model_options import ModelOptions
from foundation.model_provider import ModelContext
from foundation.tools import Tool

if TYPE_CHECKING:
    from agent.agent import Agent
    from agent.context import ContextState


_UNSET = object()
UNSET = _UNSET


@dataclass
class AgentContext:
    agent: "Agent"
    user_message: Message
    prompt: str
    messages: list[Message]
    tools: list[Tool]
    cancel_event: asyncio.Event | None
    available_skills: list[SkillDefinition] = field(default_factory=list)
    requested_skill_name: str | None = None
    context_state: "ContextState | None" = None
```

```python
# agent/agent.py
import asyncio
from collections.abc import AsyncGenerator
from dataclasses import dataclass, field

from agent.agent_events import AgentEvent, AgentMessageEvent, AgentProgressEvent, AgentToolEvent
from agent.agent_middleware import (
    AfterModelHookContext,
    AfterToolUseHookContext,
    AgentContext,
    AgentMiddleware,
    AgentRunHookContext,
    AgentStepHookContext,
    BeforeToolUseResult,
    ModelHookContext,
    ToolUseHookContext,
    UNSET,
    apply_after_model_patch,
    apply_after_tool_use_patch,
    apply_agent_context_patch,
    apply_model_context_patch,
    is_set,
)
from agent.context import ContextState, assemble_context_messages, build_context_state
from agent.tool_result_runtime import format_tool_result_for_message
from foundation.messages import Message, TextContent, ToolUseContent, ToolResultContent
from foundation.model import Model
from foundation.model_provider import ModelContext
from foundation.tool_result import error_tool_result
from foundation.tools import Tool, ToolInputValidationError, ToolNotFoundError, ToolRegistry


@dataclass
class Agent:
    model: Model
    prompt: str
    messages: list[Message] = field(default_factory=list)
    tools: list[Tool] = field(default_factory=list)
    middlewares: list[AgentMiddleware] = field(default_factory=list)
    requested_skill_name: str | None = None
    max_steps: int = 100
    max_context_messages: int | None = None
    _cancel_event: asyncio.Event | None = field(default=None, init=False, repr=False)
    _streaming: bool = field(default=False, init=False, repr=False)
    _pinned_message_count: int = field(default=0, init=False, repr=False)

    def __post_init__(self) -> None:
        self._pinned_message_count = len(self.messages)

    async def run(self, text: str) -> Message:
        final_message: Message | None = None

        async for event in self.events(text):
            if isinstance(event, AgentMessageEvent) and event.message.role == "assistant":
                final_message = event.message

        if final_message is None:
            raise RuntimeError("Agent run finished without producing an assistant message")

        return final_message

    def abort(self) -> None:
        if self._cancel_event is not None:
            self._cancel_event.set()

    async def stream(self, text: str) -> AsyncGenerator[Message]:
        async for event in self.events(text):
            if isinstance(event, AgentProgressEvent) and event.phase == "thinking" and event.snapshot is not None:
                yield event.snapshot
            elif isinstance(event, AgentMessageEvent) and event.message.role == "assistant":
                yield event.message

    async def events(self, text: str) -> AsyncGenerator[AgentEvent]:
        if self._streaming:
            raise RuntimeError("Agent is already streaming")

        self._streaming = True
        self._cancel_event = asyncio.Event()

        user_message = Message(
            role="user",
            content=[
                TextContent(type="text", text=text),
            ],
        )
        self.messages.append(user_message)
        agent_context = AgentContext(
            agent=self,
            user_message=user_message,
            prompt=self.prompt,
            messages=self.messages,
            tools=self.tools,
            cancel_event=self._cancel_event,
            requested_skill_name=self.requested_skill_name,
            context_state=None,
        )

        try:
            await self._run_before_agent_run(agent_context)

            for step_index in range(1, self.max_steps + 1):
                self._raise_if_aborted()
                await self._run_before_agent_step(agent_context, step_index)

                context_state = self._build_context_state(agent_context)
                agent_context.context_state = context_state
                model_context = ModelContext(
                    prompt=context_state.prompt,
                    messages=assemble_context_messages(context_state),
                    tools=agent_context.tools,
                    cancel_event=agent_context.cancel_event,
                )
                await self._run_before_model(agent_context, model_context, step_index)

                assistant_message: Message | None = None
                async for snapshot in self.model.stream(
                    prompt=model_context.prompt,
                    messages=model_context.messages,
                    tools=model_context.tools,
                    options=model_context.options,
                    cancel_event=model_context.cancel_event,
                ):
                    self._raise_if_aborted()
                    assistant_message = snapshot
                    if snapshot.streaming:
                        yield self._build_thinking_progress_event(snapshot)

                if assistant_message is None:
                    raise RuntimeError("Model stream produced no assistant message")

                assistant_message = self._finalize_assistant_message(assistant_message)
                assistant_message = await self._run_after_model(agent_context, assistant_message, step_index)
                agent_context.messages.append(assistant_message)
                yield AgentMessageEvent(type="message", message=assistant_message)

                tool_uses = self._extract_tool_uses(assistant_message)
                if not tool_uses:
                    await self._run_after_agent_step(agent_context, step_index)
                    await self._run_after_agent_run(agent_context)
                    return

                async for event in self._execute_tool_uses(agent_context, tool_uses, step_index):
                    yield event

                await self._run_after_agent_step(agent_context, step_index)

            raise RuntimeError(
                f"Maximum number of steps reached before the agent produced a final answer ({self.max_steps})"
            )
        finally:
            self._streaming = False
            self._cancel_event = None

    def _build_context_state(self, agent_context: AgentContext) -> ContextState:
        pinned_count = min(self._pinned_message_count, len(agent_context.messages))
        return build_context_state(
            prompt=agent_context.prompt,
            pinned_messages=agent_context.messages[:pinned_count],
            messages=agent_context.messages[pinned_count:],
            max_dynamic_messages=self.max_context_messages,
        )
```

- [ ] **Step 4: Run the focused runtime tests and verify the shared context path passes**

Run: `pytest tests/test_agent.py::test_agent_preserves_pinned_messages_in_model_context tests/test_agent.py::test_agent_uses_shared_context_trimming_for_model_messages -v`
Expected: PASS with pinned preload messages preserved in model input and trimming applied only at model-call assembly time

- [ ] **Step 5: Commit the runtime integration**

```bash
git add agent/agent.py agent/agent_middleware.py tests/test_agent.py
git commit -m "$(cat <<'EOF'
feat: assemble model context through shared runtime state

Route model calls through a shared agent-owned context state so preload messages stay pinned and later context-management work has a stable runtime attachment point.

Co-Authored-By: Claude Opus 4.7 <noreply@anthropic.com>
EOF
)"
```

### Task 3: Verify the product and shell layers stay thin while the shared runtime takes over context assembly

**Files:**
- Verify: `agent/context/__init__.py`
- Verify: `agent/context/state.py`
- Verify: `agent/agent.py`
- Verify: `agent/agent_middleware.py`
- Verify: `coding/agents/baicha_code_agent.py`
- Verify: `coding/interactive.py`
- Verify: `cli/interactive.py`
- Verify: `tests/test_agent_context.py`
- Verify: `tests/test_agent.py`
- Verify: `tests/test_coding_agent.py`
- Verify: `tests/test_coding_interactive.py`
- Verify: `tests/test_cli_interactive.py`

- [ ] **Step 1: Run the full focused verification suite**

Run: `pytest tests/test_agent_context.py tests/test_agent.py tests/test_coding_agent.py tests/test_coding_interactive.py tests/test_cli_interactive.py -v`
Expected: PASS with shared context assembly covered directly and the baicha-code / CLI integration paths still green

- [ ] **Step 2: Inspect the diff to confirm the boundary stayed narrow**

Run: `git diff -- agent/context agent/agent.py agent/agent_middleware.py tests/test_agent_context.py tests/test_agent.py coding/agents/baicha_code_agent.py coding/interactive.py cli/interactive.py tests/test_coding_agent.py tests/test_coding_interactive.py tests/test_cli_interactive.py`
Expected: the diff shows new shared context logic only under `agent/`, runtime adoption in `agent/agent.py`, and no new context-assembly ownership leaking into `coding/` or `cli/`

- [ ] **Step 3: Commit the final verification checkpoint if the earlier task commits were intentionally skipped**

```bash
# Only run this if Tasks 1-2 were implemented without individual commits.
git add agent/context agent/agent.py agent/agent_middleware.py tests/test_agent_context.py tests/test_agent.py
git commit -m "$(cat <<'EOF'
feat: add shared context management runtime path

Define a shared agent-owned context state and use it to assemble model input so roadmap P0 context work starts in the runtime layer without expanding scope into persistence or product-specific refactors.

Co-Authored-By: Claude Opus 4.7 <noreply@anthropic.com>
EOF
)"
```
