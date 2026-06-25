# Deer-Code-First Textual TUI Rewrite Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the current modal-first Textual UI with a deer-code-style chat-first controller while preserving `foundation.messages.Message`, `AgentEvent`, `Agent.events()`, and `create_coding_agent(...)`.

**Architecture:** Keep one `BaichaApp` controller as the orchestration point for user input, pending approval/question state, agent streaming, and panel updates. Treat chat as the only primary input surface, keep editor/terminal/todo as passive side panels, and keep `cli/tui_adapter.py` focused on mapping `AgentEvent` values into display actions rather than owning interaction state.

**Tech Stack:** Python 3.13, Textual, asyncio, pytest, pytest-asyncio

---

## File Structure

### Core app/controller
- Modify: `cli/app.py`
  - Rewrite pending interaction flow around chat-visible prompts and one main input path.
  - Remove modal-specific input handling and widget focus logic.
- Modify: `cli/interactive.py`
  - Keep agent startup on `run_textual_app(...)` and ensure callback injection continues to use the app methods after the controller rewrite.
- Modify: `cli/__init__.py`
  - Keep `BaichaApp` / `run_textual_app` exports aligned with the rewritten app surface.

### Passive panel components
- Modify: `cli/components/chat/chat_view.py`
  - Keep transcript + input + loading state as the primary interaction surface.
- Modify: `cli/components/chat/message_list.py`
  - Support chat-visible system prompts for pending approval/question states.
- Modify: `cli/components/editor/editor_tabs.py`
  - Keep file-open / refresh behavior display-oriented.
- Modify: `cli/components/terminal/terminal_view.py`
  - Keep tool/search/list output scrollback simple.
- Modify: `cli/components/todo/todo_list_view.py`
  - Keep latest `todo_write` snapshot readable without adding interaction logic.

### Event adapter
- Modify: `cli/tui_adapter.py`
  - Preserve `AgentEvent -> panel action` translation.
  - Keep pending interaction parsing out of the adapter.

### Removal targets
- Delete: `cli/components/modals/__init__.py`
- Delete: `cli/components/modals/approval_modal.py`
- Delete: `cli/components/modals/question_modal.py`
- Delete: `cli/tui.py`
- Delete: `cli/tui_state.py`
- Delete: `tests/test_cli_tui.py`
- Delete: `tests/test_cli_tui_state.py`

### Tests
- Modify: `tests/test_cli_app.py`
  - Rewrite around chat-first pending interactions and single-input routing.
- Modify: `tests/test_cli_components.py`
  - Keep component coverage for passive panels.
- Modify: `tests/test_cli_tui_adapter.py`
  - Keep adapter coverage after action-shape changes.
- Modify: `tests/test_cli_interactive.py`
  - Keep startup wiring coverage.
- Modify: `tests/test_cli_main.py`
  - Keep main-entry routing expectations stable.

### Tracking docs
- Modify: `HELIXENT_REPLICA_TODO.md`
  - Replace modal-first TUI checklist items with the approved deer-code-first rewrite milestones.

---

### Task 1: Lock the chat-first controller contract in tests

**Files:**
- Modify: `tests/test_cli_app.py`
- Modify: `tests/test_cli_interactive.py`
- Test: `tests/test_cli_app.py`
- Test: `tests/test_cli_interactive.py`

- [ ] **Step 1: Rewrite the app-level tests so they describe chat-first pending interactions**

Replace the modal-specific tests in `tests/test_cli_app.py` with controller tests that assert pending approval/question state is rendered into chat and answered through the same chat input.

```python
import asyncio
from pathlib import Path

import pytest

from agent.agent_events import AgentMessageEvent, AgentProgressEvent, AgentToolEvent
from cli.app import BaichaApp
from cli.command_registry import BUILTIN_COMMANDS, SlashCommand
from cli.components.chat.chat_view import ChatView
from cli.components.chat.loading_indicator import LoadingIndicator
from cli.components.chat.message_list import MessageList
from cli.components.editor.editor_tabs import EditorTabs
from cli.components.terminal.terminal_view import TerminalView
from foundation.messages import Message, TextContent, ToolResultContent, ToolUseContent


class IdleAgent:
    async def events(self, text: str):
        if False:
            yield text


@pytest.mark.asyncio
async def test_app_composes_textual_shell_regions() -> None:
    app = BaichaApp(agent=IdleAgent(), commands=BUILTIN_COMMANDS, cwd="/tmp/project")

    async with app.run_test() as pilot:
        assert app.query_one("#header")
        assert app.query_one("#chat-view")
        assert app.query_one("#right-panel")
        assert app.query_one("#editor-tabs")
        assert app.query_one("#bottom-right-tabs")
        assert app.query_one("#terminal-view")
        assert app.query_one("#todo-list-view")
        assert app.query_one("#footer")


@pytest.mark.asyncio
async def test_pending_approval_renders_into_chat_and_resolves_from_chat_input() -> None:
    app = BaichaApp(agent=IdleAgent(), commands=BUILTIN_COMMANDS, cwd="/tmp/project")

    async with app.run_test() as pilot:
        pending = asyncio.create_task(
            app.ask_tool_approval(
                ToolUseContent(type="tool_use", id="tool-1", name="write_file", input={"path": "tmp.txt"})
            )
        )
        await pilot.pause()

        messages = app.query_one("#message-list", MessageList).messages
        assert any("allow_once" in text for _, text in messages)
        assert app.has_pending_interaction is True

        await app.handle_prompt_submission("allow_once")
        assert await pending == "allow_once"
        assert app.has_pending_interaction is False


@pytest.mark.asyncio
async def test_invalid_approval_reply_stays_pending_and_adds_guidance() -> None:
    app = BaichaApp(agent=IdleAgent(), commands=BUILTIN_COMMANDS, cwd="/tmp/project")

    async with app.run_test() as pilot:
        pending = asyncio.create_task(
            app.ask_tool_approval(
                ToolUseContent(type="tool_use", id="tool-1", name="write_file", input={})
            )
        )
        await pilot.pause()

        await app.handle_prompt_submission("yes")
        assert pending.done() is False
        assert app.has_pending_interaction is True
        assert "allow_once" in app.query_one("#message-list", MessageList).messages[-1][1]

        await app.handle_prompt_submission("deny")
        assert await pending == "deny"


@pytest.mark.asyncio
async def test_pending_question_renders_into_chat_and_accepts_single_select_reply() -> None:
    app = BaichaApp(agent=IdleAgent(), commands=BUILTIN_COMMANDS, cwd="/tmp/project")
    params = {
        "questions": [
            {
                "header": "Mode",
                "question": "Pick one?",
                "multi_select": False,
                "options": [
                    {"label": "A", "description": "Option A"},
                    {"label": "B", "description": "Option B"},
                ],
            }
        ]
    }

    async with app.run_test() as pilot:
        pending = asyncio.create_task(app.ask_user_question(params))
        await pilot.pause()

        messages = app.query_one("#message-list", MessageList).messages
        assert any("Pick one?" in text for _, text in messages)
        assert app.has_pending_interaction is True

        await app.handle_prompt_submission("A")
        assert await pending == {"answers": [{"question_index": 0, "selected_labels": ["A"]}]}
        assert app.has_pending_interaction is False


@pytest.mark.asyncio
async def test_pending_question_accepts_multi_select_reply() -> None:
    app = BaichaApp(agent=IdleAgent(), commands=BUILTIN_COMMANDS, cwd="/tmp/project")
    params = {
        "questions": [
            {
                "header": "Tools",
                "question": "Pick tools",
                "multi_select": True,
                "options": [
                    {"label": "Read", "description": "Read files"},
                    {"label": "Write", "description": "Write files"},
                    {"label": "Bash", "description": "Run shell"},
                ],
            }
        ]
    }

    async with app.run_test() as pilot:
        pending = asyncio.create_task(app.ask_user_question(params))
        await pilot.pause()

        await app.handle_prompt_submission("Read, Bash")
        assert await pending == {
            "answers": [{"question_index": 0, "selected_labels": ["Read", "Bash"]}]
        }


@pytest.mark.asyncio
async def test_invalid_question_reply_stays_pending_and_adds_guidance() -> None:
    app = BaichaApp(agent=IdleAgent(), commands=BUILTIN_COMMANDS, cwd="/tmp/project")
    params = {
        "questions": [
            {
                "header": "Mode",
                "question": "Pick one?",
                "multi_select": False,
                "options": [
                    {"label": "A", "description": "Option A"},
                    {"label": "B", "description": "Option B"},
                ],
            }
        ]
    }

    async with app.run_test() as pilot:
        pending = asyncio.create_task(app.ask_user_question(params))
        await pilot.pause()

        await app.handle_prompt_submission("C")
        assert pending.done() is False
        assert app.has_pending_interaction is True
        assert "A" in app.query_one("#message-list", MessageList).messages[-1][1]


@pytest.mark.asyncio
async def test_pending_interaction_blocks_normal_prompt_routing_until_resolved() -> None:
    class RecordingAgent:
        def __init__(self) -> None:
            self.calls: list[str] = []

        async def events(self, text: str):
            self.calls.append(text)
            if False:
                yield text

    agent = RecordingAgent()
    app = BaichaApp(agent=agent, commands=BUILTIN_COMMANDS, cwd="/tmp/project")

    async with app.run_test() as pilot:
        pending = asyncio.create_task(
            app.ask_tool_approval(ToolUseContent(type="tool_use", id="tool-1", name="write_file", input={}))
        )
        await pilot.pause()

        await app.handle_prompt_submission("please continue")
        assert agent.calls == []

        await app.handle_prompt_submission("allow_once")
        assert await pending == "allow_once"


@pytest.mark.asyncio
async def test_help_slash_command_adds_help_message() -> None:
    app = BaichaApp(agent=IdleAgent(), commands=BUILTIN_COMMANDS, cwd="/tmp/project")

    async with app.run_test() as pilot:
        await app.handle_prompt_submission("/help")
        messages = app.query_one("#message-list", MessageList).messages
        assert any("Available slash commands" in text for _, text in messages)


@pytest.mark.asyncio
async def test_skill_slash_command_sets_requested_skill_name() -> None:
    class SkillAgent:
        def __init__(self):
            self.requested_skill_name = None
            self.calls: list[tuple[str, str | None]] = []

        async def events(self, text: str):
            self.calls.append((text, self.requested_skill_name))
            if False:
                yield text

    commands = BUILTIN_COMMANDS + [SlashCommand(name="review", description="Review code", type="skill")]
    agent = SkillAgent()
    app = BaichaApp(agent=agent, commands=commands, cwd="/tmp/project")

    async with app.run_test() as pilot:
        await app.handle_prompt_submission("/review this diff")
        assert agent.calls == [("/review this diff", "review")]
        assert agent.requested_skill_name is None
```

Update `tests/test_cli_interactive.py` so startup still asserts callback injection through `agent_factory`.

```python
class FakeApp:
    async def ask_user_question(self, params):
        return params

    async def ask_tool_approval(self, tool_use):
        return "allow_once"


def fake_run_textual_app(*, agent=None, commands, cwd, agent_factory=None):
    created["run_textual_app"] = {
        "agent": agent,
        "commands": commands,
        "cwd": cwd,
        "agent_factory": agent_factory,
    }
    if agent_factory is not None:
        created["built_agent"] = agent_factory(FakeApp())
```

- [ ] **Step 2: Run the focused controller tests to verify they fail on the current modal-first app**

Run:

```bash
pytest tests/test_cli_app.py tests/test_cli_interactive.py -v
```

Expected: FAIL because the current app still depends on modal widgets and does not treat chat as the single input path for approval/question flows.

- [ ] **Step 3: Commit the failing-test baseline before implementing**

```bash
git add tests/test_cli_app.py tests/test_cli_interactive.py
git commit -m "test: pin chat-first textual controller behavior"
```

### Task 2: Rewrite `BaichaApp` around one main chat input path

**Files:**
- Modify: `cli/app.py`
- Modify: `cli/interactive.py`
- Test: `tests/test_cli_app.py`
- Test: `tests/test_cli_interactive.py`

- [ ] **Step 1: Replace modal state with explicit pending-interaction state in `cli/app.py`**

Introduce small controller dataclasses near the top of `cli/app.py` so app logic has one place to store pending interactions.

```python
from dataclasses import dataclass
from typing import Literal


ApprovalDecision = Literal["allow_once", "allow_always_project", "deny"]


@dataclass
class PendingApproval:
    future: asyncio.Future[str]
    tool_use: ToolUseContent


@dataclass
class PendingQuestion:
    future: asyncio.Future[ToolInput]
    params: ToolInput
```

- [ ] **Step 2: Remove modal composition and add a controller-visible pending-interaction property**

Update `BaichaApp.compose()` and `__init__()` so the screen is just the multi-panel layout, with no modal widgets mounted.

```python
class BaichaApp(App[None]):
    def __init__(self, *, agent: Agent, commands: list[SlashCommand], cwd: str):
        super().__init__()
        self.agent = agent
        self.commands = commands
        self.cwd = cwd
        self._pending_approval: PendingApproval | None = None
        self._pending_question: PendingQuestion | None = None

    @property
    def has_pending_interaction(self) -> bool:
        return self._pending_approval is not None or self._pending_question is not None

    def compose(self) -> ComposeResult:
        yield Header(id="header")
        with Vertical(id="left-panel"):
            yield ChatView(id="chat-view")
        with Vertical(id="right-panel"):
            yield EditorTabs(id="editor-tabs")
            with TabbedContent(id="bottom-right-tabs"):
                with TabPane("Terminal", id="terminal-tab"):
                    yield TerminalView(id="terminal-view")
                with TabPane("To-do", id="todo-tab"):
                    yield TodoListView(id="todo-list-view")
        yield Footer(id="footer")
```

- [ ] **Step 3: Route chat submissions through pending-interaction resolution before built-ins or agent prompts**

Rewrite `handle_prompt_submission()` so the single chat input path checks for pending approval/question state first.

```python
async def handle_prompt_submission(self, text: str) -> None:
    text = text.strip()
    if not text:
        return

    if self._pending_approval is not None:
        self._resolve_pending_approval_from_chat(text)
        return

    if self._pending_question is not None:
        self._resolve_pending_question_from_chat(text)
        return

    builtin = resolve_builtin_command(text)
    if builtin is not None:
        await self._handle_builtin_command(builtin.name, builtin.args)
        return

    submission = build_prompt_submission(text, self.commands)
    if text.startswith("/") and submission.requested_skill_name is None:
        self.query_one("#chat-view", ChatView).add_message(
            role="assistant",
            text=f"Unknown command: `{text.split(maxsplit=1)[0]}`. Run `/help` to see available commands.",
        )
        return

    await self._run_agent_submission(submission)
```

- [ ] **Step 4: Render approval requests into chat and resolve them from exact chat replies**

Add helpers that append system messages into chat and validate exact approval reply tokens.

```python
def _render_pending_approval_prompt(self, tool_use: ToolUseContent) -> None:
    self.query_one("#chat-view", ChatView).add_message(
        role="system",
        text=(
            "Approval required\n"
            f"Tool: {tool_use.name}\n"
            "Reply with exactly one of:\n"
            "- allow_once\n"
            "- allow_always_project\n"
            "- deny"
        ),
    )


async def ask_tool_approval(self, tool_use: ToolUseContent) -> str:
    if self._pending_approval is not None:
        raise RuntimeError("Approval request already pending")
    loop = asyncio.get_running_loop()
    future = loop.create_future()
    self._pending_approval = PendingApproval(future=future, tool_use=tool_use)
    self._render_pending_approval_prompt(tool_use)
    return await future


def _resolve_pending_approval_from_chat(self, text: str) -> None:
    assert self._pending_approval is not None
    if text not in {"allow_once", "allow_always_project", "deny"}:
        self.query_one("#chat-view", ChatView).add_message(
            role="system",
            text="Invalid approval reply. Type allow_once, allow_always_project, or deny.",
        )
        return

    pending = self._pending_approval
    self._pending_approval = None
    pending.future.set_result(text)
    self.query_one("#chat-view", ChatView).add_message(role="user", text=text)
    self.query_one("#chat-view", ChatView).add_message(role="system", text="Approval recorded.")
```

- [ ] **Step 5: Render `ask_user_question` requests into chat and resolve them from labeled replies**

Add helpers that format the question into chat and parse single-select / multi-select answers from the same input field.

```python
def _render_pending_question_prompt(self, params: ToolInput) -> None:
    questions = params.get("questions") if isinstance(params, dict) else []
    first_question = questions[0] if questions else {}
    options = first_question.get("options", []) if isinstance(first_question, dict) else []
    lines = [first_question.get("header", "Question"), first_question.get("question", "")]
    for option in options:
        if isinstance(option, dict) and isinstance(option.get("label"), str):
            label = option["label"]
            description = option.get("description")
            if isinstance(description, str) and description:
                lines.append(f"- {label}: {description}")
            else:
                lines.append(f"- {label}")
    multi_select = bool(first_question.get("multi_select")) if isinstance(first_question, dict) else False
    reply_hint = "Reply with comma-separated labels." if multi_select else "Reply with one label."
    lines.append(reply_hint)
    self.query_one("#chat-view", ChatView).add_message(role="system", text="\n".join(lines))


async def ask_user_question(self, params: ToolInput) -> ToolInput:
    if self._pending_question is not None:
        raise RuntimeError("Question request already pending")
    loop = asyncio.get_running_loop()
    future = loop.create_future()
    self._pending_question = PendingQuestion(future=future, params=params)
    self._render_pending_question_prompt(params)
    return await future


def _resolve_pending_question_from_chat(self, text: str) -> None:
    assert self._pending_question is not None
    params = self._pending_question.params
    questions = params.get("questions") if isinstance(params, dict) else None
    first_question = questions[0] if isinstance(questions, list) and questions else None
    options = first_question.get("options") if isinstance(first_question, dict) else None
    if not isinstance(options, list):
        self.query_one("#chat-view", ChatView).add_message(role="system", text="Question is malformed.")
        return

    allowed_labels = [option.get("label") for option in options if isinstance(option, dict) and isinstance(option.get("label"), str)]
    multi_select = bool(first_question.get("multi_select")) if isinstance(first_question, dict) else False
    selected_labels = [part.strip() for part in text.split(",")] if multi_select else [text]
    selected_labels = [label for label in selected_labels if label]
    result = {"answers": [{"question_index": 0, "selected_labels": selected_labels}]}

    try:
        validate_result(params, result)
    except ValueError:
        self.query_one("#chat-view", ChatView).add_message(
            role="system",
            text=f"Invalid answer. Reply using these labels: {', '.join(allowed_labels)}",
        )
        return

    pending = self._pending_question
    self._pending_question = None
    pending.future.set_result(result)
    self.query_one("#chat-view", ChatView).add_message(role="user", text=text)
    self.query_one("#chat-view", ChatView).add_message(role="system", text="Answer recorded.")
```

- [ ] **Step 6: Keep Textual input wiring thin and controller-owned**

Shrink `on_input_submitted()` so it only forwards chat input into `handle_prompt_submission()` and refocuses the same input after each turn.

```python
def on_input_submitted(self, event: Input.Submitted) -> None:
    if event.input.id != "chat-input":
        return
    text = event.value.strip()
    if not text:
        return
    event.input.value = ""
    self.run_worker(self.handle_prompt_submission(text), exclusive=True)
```

- [ ] **Step 7: Keep startup wiring stable after the controller rewrite**

Keep `cli/interactive.py` on the existing `agent_factory` pattern so callback bridges remain app-owned.

```python
run_textual_app(
    commands=commands,
    cwd=str(Path.cwd()),
    agent_factory=lambda app: create_coding_agent(
        model=model,
        cwd=str(Path.cwd()),
        skills_dirs=skills_dirs,
        ask_user_question=app.ask_user_question,
        ask_tool_approval=app.ask_tool_approval,
    ),
)
```

- [ ] **Step 8: Run the controller test slice and verify it passes**

Run:

```bash
pytest tests/test_cli_app.py tests/test_cli_interactive.py -v
```

Expected: PASS with the chat-first pending interaction tests green and startup callback wiring still intact.

- [ ] **Step 9: Commit the controller rewrite**

```bash
git add cli/app.py cli/interactive.py tests/test_cli_app.py tests/test_cli_interactive.py
git commit -m "feat: rewrite textual app around chat-first interactions"
```

### Task 3: Simplify passive panels and keep adapter boundaries clean

**Files:**
- Modify: `cli/components/chat/chat_view.py`
- Modify: `cli/components/chat/message_list.py`
- Modify: `cli/components/editor/editor_tabs.py`
- Modify: `cli/components/terminal/terminal_view.py`
- Modify: `cli/components/todo/todo_list_view.py`
- Modify: `cli/tui_adapter.py`
- Modify: `tests/test_cli_components.py`
- Modify: `tests/test_cli_tui_adapter.py`
- Test: `tests/test_cli_components.py`
- Test: `tests/test_cli_tui_adapter.py`

- [ ] **Step 1: Adjust component tests so panels stay display-oriented instead of interaction-heavy**

Update `tests/test_cli_components.py` to keep coverage on passive rendering responsibilities only.

```python
from pathlib import Path

from cli.components.editor.editor_tabs import EditorTabs
from cli.components.terminal.terminal_view import TerminalView
from cli.components.todo.todo_list_view import TodoListView


def test_terminal_view_records_lines() -> None:
    view = TerminalView()
    view.write("$ pwd")
    view.write("/tmp/project", muted=True)

    assert view.lines == [
        ("$ pwd", False),
        ("/tmp/project", True),
    ]


def test_todo_list_view_tracks_items() -> None:
    view = TodoListView()
    view.update_items(
        [
            {"id": "1", "content": "first", "status": "pending"},
            {"id": "2", "content": "second", "status": "completed"},
        ]
    )

    assert [(item.id, item.content, item.status) for item in view.items] == [
        ("1", "first", "pending"),
        ("2", "second", "completed"),
    ]


def test_editor_tabs_open_file_tracks_active_path(tmp_path: Path) -> None:
    path = tmp_path / "example.py"
    tabs = EditorTabs()

    tabs.open_file(str(path), "print('hello')\n")

    assert tabs.active_path == str(path)
    assert str(path) in tabs.open_paths
```

Update `tests/test_cli_tui_adapter.py` so it keeps approval/question state out of the adapter contract.

```python
import json

from agent.agent_events import AgentMessageEvent, AgentProgressEvent, AgentToolEvent
from cli.tui_adapter import AppendChatMessage, AppendTerminalLine, ReplaceTodos, SetGenerating, actions_for_event
from foundation.messages import Message, TextContent, ToolResultContent, ToolUseContent


def test_actions_for_message_event_emits_chat_append() -> None:
    actions = actions_for_event(
        AgentMessageEvent(
            type="message",
            message=Message(role="assistant", content=[TextContent(type="text", text="hello")]),
        )
    )

    assert actions == [AppendChatMessage(role="assistant", text="hello")]


def test_actions_for_progress_event_emits_generating_state() -> None:
    actions = actions_for_event(AgentProgressEvent(type="progress", phase="thinking"))

    assert actions == [SetGenerating(value=True, status_text="Thinking...")]


def test_actions_for_tool_progress_event_emits_terminal_line() -> None:
    actions = actions_for_event(
        AgentProgressEvent(type="progress", phase="tool", tool_name="read_file", status="started")
    )

    assert actions == [AppendTerminalLine(text="Running tool: read_file", muted=True)]


def test_actions_for_todo_write_emits_replace_todos() -> None:
    payload = json.dumps({"ok": True, "data": {"todos": [{"id": "1", "content": "first", "status": "pending"}]}})
    actions = actions_for_event(
        AgentToolEvent(
            type="tool",
            status="completed",
            tool_use=ToolUseContent(type="tool_use", id="tool-1", name="todo_write", input={}),
            result_message=Message(
                role="tool",
                content=[ToolResultContent(type="tool_result", tool_use_id="tool-1", content=payload)],
            ),
        )
    )

    assert actions == [ReplaceTodos(items=[{"id": "1", "content": "first", "status": "pending"}])]
```

- [ ] **Step 2: Run the passive-panel test slice to verify any stale interaction assumptions fail**

Run:

```bash
pytest tests/test_cli_components.py tests/test_cli_tui_adapter.py -v
```

Expected: FAIL if any component or adapter code still assumes modal-first interaction responsibilities.

- [ ] **Step 3: Simplify the chat and panel components to match the new controller split**

Keep `ChatView` focused on transcript + loading indicator + one input field.

```python
class ChatView(Vertical):
    def compose(self) -> ComposeResult:
        yield MessageList(id="message-list")
        yield LoadingIndicator(id="loading-indicator")
        yield ChatInput(id="chat-input", placeholder="Type a message and press Enter...")

    def add_message(self, *, role: str, text: str) -> None:
        self.query_one("#message-list", MessageList).add_message(role=role, text=text)

    def focus_input(self) -> None:
        self.query_one("#chat-input", ChatInput).focus()
```

Keep `EditorTabs` display-oriented by always accepting explicit file text when the app has it.

```python
def open_file(self, path: str, file_text: str | None = None) -> None:
    pane_id = self._pane_id(path)
    if path not in self.open_paths:
        self.open_paths.append(path)
        self.add_pane(EditorTab(path=path, id=pane_id))
    self.active = pane_id
    self.active_path = path
    self.get_pane(pane_id).update_text(file_text)
```

Keep `TerminalView` and `TodoListView` as simple stateful displays.

```python
class TerminalView(VerticalScroll):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.lines: list[tuple[str, bool]] = []

    def write(self, text: str, muted: bool = False) -> None:
        self.lines.append((text, muted))
        self.mount(Static(text, classes="muted" if muted else ""))
        self.scroll_end(animate=False)
```

```python
class TodoListView(Static):
    def update_items(self, items: list[dict]) -> None:
        self.items = [TodoItem(**item) for item in items]
        markers = {"pending": "[ ]", "in_progress": "[•]", "completed": "[x]"}
        lines = [f"{markers.get(item.status, '[ ]')} {item.content}" for item in self.items]
        self.update("\n".join(lines) if lines else "(No TODO found)")
```

- [ ] **Step 4: Keep `cli/tui_adapter.py` limited to event rendering actions**

Do not add pending-interaction parsing here. Keep it purely about mapping `AgentEvent` values to UI actions.

```python
def actions_for_event(event: AgentEvent) -> list[TuiAction]:
    if isinstance(event, AgentMessageEvent):
        text = _message_text(event.message)
        return [AppendChatMessage(role=event.message.role, text=text)] if text else []

    if isinstance(event, AgentProgressEvent):
        if event.phase == "thinking":
            return [SetGenerating(value=True, status_text="Thinking...")]
        if event.phase == "tool" and event.tool_name and event.status == "started":
            return [AppendTerminalLine(text=f"Running tool: {event.tool_name}", muted=True)]
        return []

    if isinstance(event, AgentToolEvent):
        if event.tool_use.name == "todo_write":
            todos = _todos_from_result(event.result_message)
            return [ReplaceTodos(items=todos)] if todos is not None else []
        if event.tool_use.name in {"read_file", "write_file", "str_replace", "apply_patch"}:
            path = event.tool_use.input.get("path")
            if isinstance(path, str):
                content = _tool_result_text(event.result_message)
                return [OpenEditorFile(path=path, content=content)]
        return []

    return []
```

- [ ] **Step 5: Run the passive-panel and adapter tests to verify they pass**

Run:

```bash
pytest tests/test_cli_components.py tests/test_cli_tui_adapter.py -v
```

Expected: PASS with component responsibilities and adapter boundaries matching the deer-code-style controller split.

- [ ] **Step 6: Commit the panel simplification work**

```bash
git add cli/components/chat/chat_view.py cli/components/chat/message_list.py cli/components/editor/editor_tabs.py cli/components/terminal/terminal_view.py cli/components/todo/todo_list_view.py cli/tui_adapter.py tests/test_cli_components.py tests/test_cli_tui_adapter.py
git commit -m "refactor: simplify textual panels and adapter boundaries"
```

### Task 4: Remove modal-first infrastructure and stale legacy TUI paths

**Files:**
- Delete: `cli/components/modals/__init__.py`
- Delete: `cli/components/modals/approval_modal.py`
- Delete: `cli/components/modals/question_modal.py`
- Delete: `cli/tui.py`
- Delete: `cli/tui_state.py`
- Delete: `tests/test_cli_tui.py`
- Delete: `tests/test_cli_tui_state.py`
- Modify: `cli/__init__.py`
- Modify: `tests/test_cli_main.py`
- Test: `tests/test_cli_main.py`

- [ ] **Step 1: Remove stale modal imports and legacy TUI exports**

Update `cli/__init__.py` so it exports only the Textual app surface that remains after the rewrite.

```python
from .app import BaichaApp, run_textual_app
from .command_registry import BUILTIN_COMMANDS, load_available_commands
from .config import CliConfig, ModelConfigEntry, load_config, resolve_default_model_entry
from .providers import create_provider

__all__ = [
    "BUILTIN_COMMANDS",
    "BaichaApp",
    "CliConfig",
    "ModelConfigEntry",
    "create_provider",
    "load_available_commands",
    "load_config",
    "resolve_default_model_entry",
    "run_textual_app",
]
```

- [ ] **Step 2: Delete the obsolete modal and legacy-TUI files**

Run:

```bash
rm cli/components/modals/__init__.py cli/components/modals/approval_modal.py cli/components/modals/question_modal.py cli/tui.py cli/tui_state.py tests/test_cli_tui.py tests/test_cli_tui_state.py
```

- [ ] **Step 3: Keep `tests/test_cli_main.py` focused on the live interactive entry path**

Ensure the main CLI test still targets `run_interactive()` rather than any removed `run_tui()` path.

```python
def test_main_without_command_runs_interactive(monkeypatch) -> None:
    called: dict[str, object] = {}

    monkeypatch.setattr("cli.main.run_interactive", lambda config_path=None: called.setdefault("interactive", config_path) or 0)

    exit_code = main([])

    assert exit_code == 0
    assert "interactive" in called
```

- [ ] **Step 4: Run the routing regression test slice**

Run:

```bash
pytest tests/test_cli_main.py tests/test_cli_interactive.py -v
```

Expected: PASS with no remaining imports or references to deleted modal/legacy TUI files.

- [ ] **Step 5: Commit the removal of the legacy paths**

```bash
git add cli/__init__.py tests/test_cli_main.py
git add -u cli/components/modals cli/tui.py cli/tui_state.py tests/test_cli_tui.py tests/test_cli_tui_state.py
git commit -m "refactor: remove modal-first and legacy tui paths"
```

### Task 5: Rewrite the project todo and verify the new Textual path end-to-end

**Files:**
- Modify: `HELIXENT_REPLICA_TODO.md`
- Modify: `tests/test_cli_app.py`
- Modify: `tests/test_cli_components.py`
- Modify: `tests/test_cli_tui_adapter.py`
- Modify: `tests/test_cli_interactive.py`
- Modify: `tests/test_cli_main.py`
- Test: `tests/test_cli_app.py`
- Test: `tests/test_cli_components.py`
- Test: `tests/test_cli_tui_adapter.py`
- Test: `tests/test_cli_interactive.py`
- Test: `tests/test_cli_main.py`

- [ ] **Step 1: Rewrite the TUI section in `HELIXENT_REPLICA_TODO.md` so it matches the approved redesign**

Replace the old 10.2–10.6 TUI checklist with rewrite-oriented milestones.

```markdown
### 10.2 Deer-code-first Textual 主骨架
- [ ] deer-code-first `BaichaApp` / controller 重写
- [ ] 单一 chat input 主交互路径
- [ ] Header / Footer
- [ ] 左侧 Chat transcript + input
- [ ] 右侧 Editor Tabs
- [ ] 下方 Terminal / Todo tabs
- [ ] 主题与布局

### 10.3 TUI 事件适配层
- [ ] `AgentMessageEvent -> Chat`
- [ ] `AgentProgressEvent -> loading/status`
- [ ] `AgentToolEvent -> Terminal`
- [ ] `AgentToolEvent -> Todo`
- [ ] `AgentToolEvent -> Editor`
- [ ] 保持 `AgentEvent` 作为 UI 契约

### 10.4 Chat-first pending interaction 流
- [ ] approval 以 chat pending prompt 呈现
- [ ] `ask_user_question` 以 chat pending prompt 呈现
- [ ] approval 通过下一条 chat reply 解析
- [ ] question 通过下一条 chat reply 解析
- [ ] 非法回复保持 pending 并给出纠正提示
- [ ] pending interaction 阻塞普通 prompt 直到解决

### 10.5 Side panels 保持被动展示
- [ ] editor 由文件类工具驱动打开/刷新
- [ ] terminal 展示 shell/search/list 输出
- [ ] todo panel 展示 `todo_write` 最新状态
- [ ] 去掉 modal-first 交互假设

### 10.6 Textual 验证与体验对齐
- [ ] `/help`
- [ ] `/clear`
- [ ] `/exit`
- [ ] skill slash command 路由
- [ ] 重写 Textual integration tests
- [ ] 手动 smoke test chat / editor / terminal / todo 四块区域
```

- [ ] **Step 2: Run the full Textual-focused regression slice**

Run:

```bash
pytest tests/test_cli_app.py tests/test_cli_components.py tests/test_cli_tui_adapter.py tests/test_cli_interactive.py tests/test_cli_main.py -v
```

Expected: PASS with the rewritten app, passive panels, and startup path all covered.

- [ ] **Step 3: Run one manual smoke test of the rewritten UI**

Run:

```bash
uv run python main.py
```

Verify manually:
- the Textual app launches into the multi-panel layout
- the left chat panel accepts normal prompts
- `/help` renders into chat
- an approval request appears as a chat-visible system prompt
- an `ask_user_question` request appears as a chat-visible system prompt
- the next chat reply resolves the pending interaction
- editor, terminal, and todo panels keep updating from tool activity

- [ ] **Step 4: Commit the TODO rewrite and final TUI verification**

```bash
git add HELIXENT_REPLICA_TODO.md tests/test_cli_app.py tests/test_cli_components.py tests/test_cli_tui_adapter.py tests/test_cli_interactive.py tests/test_cli_main.py
git commit -m "feat: finalize deer-code-first textual tui rewrite"
```

---

## Self-Review

### Spec coverage
- Deer-code-first app/controller rewrite: covered by Task 2.
- One main chat input path: covered by Task 2.
- Approval and `ask_user_question` as chat-visible pending prompts: covered by Task 2.
- Passive editor / terminal / todo panels: covered by Task 3.
- Removal of modal-first interaction architecture: covered by Task 4.
- Rewrite of integration tests and todo roadmap: covered by Tasks 1 and 5.

### Placeholder scan
- No `TBD`, `TODO`, or “implement later” placeholders remain.
- Every task includes exact files, code snippets, and verification commands.
- Commands are concrete and scoped to the rewritten Textual path.

### Type consistency
- The plan consistently uses `BaichaApp`, `run_textual_app`, `AgentEvent`, `ask_tool_approval`, `ask_user_question`, `validate_result`, and `requested_skill_name`.
- Pending interaction state stays in `cli/app.py`; `cli/tui_adapter.py` remains display-only throughout.
