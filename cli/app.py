import asyncio
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import cast

from coding.tools.ask_user_question_tool import validate_result

from agent.agent import Agent
from agent.agent_events import AgentEvent
from foundation.messages import ToolUseContent
from foundation.tools import ToolInput
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Vertical
from textual.widgets import Footer, Header, Input, TabbedContent, TabPane

from .command_registry import (
    PromptSubmission,
    SlashCommand,
    build_prompt_submission,
    format_help,
    resolve_builtin_command,
)
from .components.chat.chat_view import ChatView
from .components.chat.message_list import MessageList
from .components.editor.editor_tabs import EditorTabs
from .components.terminal.terminal_view import TerminalView
from .components.todo.todo_list_view import TodoListView
from .theme import BAICHA_DARK_THEME
from .tui_adapter import (
    AppendChatMessage,
    AppendTerminalLine,
    OpenEditorFile,
    ReplaceTodos,
    SetGenerating,
    actions_for_event,
)


@dataclass
class PendingApproval:
    future: asyncio.Future[str]
    tool_use: ToolUseContent


@dataclass
class PendingQuestion:
    future: asyncio.Future[ToolInput]
    params: ToolInput


class BaichaApp(App[None]):
    CSS = """
    Screen {
        layout: horizontal;
        background: $background;
    }

    #left-panel {
        width: 3fr;
        background: $panel;
    }

    #right-panel {
        width: 4fr;
        background: $boost;
    }

    #editor-tabs {
        height: 70%;
    }

    #bottom-right-tabs {
        height: 30%;
        background: $panel;
    }
    """

    BINDINGS = [
        Binding("ctrl+c", "quit", "Quit", show=False),
    ]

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

    def on_mount(self) -> None:
        self.register_theme(BAICHA_DARK_THEME)
        self.theme = BAICHA_DARK_THEME.name
        self.sub_title = self.cwd
        self.query_one("#chat-view", ChatView).focus_input()

    def apply_agent_event(self, event: AgentEvent) -> None:
        loading_indicator = self.query_one("#loading-indicator")
        if event.type == "message":
            loading_indicator.display = False

        for action in actions_for_event(event):
            if isinstance(action, AppendChatMessage):
                self.query_one("#chat-view", ChatView).add_message(role=action.role, text=action.text)
            elif isinstance(action, SetGenerating):
                loading_indicator.update(action.status_text)
                loading_indicator.display = action.value
            elif isinstance(action, AppendTerminalLine):
                self.query_one("#terminal-view", TerminalView).write(action.text, muted=action.muted)
            elif isinstance(action, ReplaceTodos):
                self.query_one("#todo-list-view", TodoListView).update_items(action.items)
            elif isinstance(action, OpenEditorFile):
                editor = self.query_one("#editor-tabs", EditorTabs)
                if action.content is not None:
                    editor.open_file(action.path, action.content)
                elif Path(action.path).exists():
                    editor.open_file(action.path)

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

    async def _handle_builtin_command(self, name: str, args: str) -> None:
        chat = self.query_one("#chat-view", ChatView)
        if name == "help":
            chat.add_message(role="assistant", text=format_help(self.commands, args or None))
            return
        if name == "clear":
            message_list = chat.query_one("#message-list", MessageList)
            message_list.messages.clear()
            await message_list.remove_children()
            return
        if name == "exit":
            self.exit()

    async def _run_agent_submission(self, submission: PromptSubmission) -> None:
        supports_requested_skill_name = hasattr(self.agent, "requested_skill_name")
        previous_requested_skill_name = getattr(self.agent, "requested_skill_name", None)
        if supports_requested_skill_name:
            self.agent.requested_skill_name = submission.requested_skill_name
        self.query_one("#chat-view", ChatView).add_message(role="user", text=submission.text)
        try:
            async for event in self.agent.events(submission.text):
                self.apply_agent_event(event)
        finally:
            if supports_requested_skill_name:
                self.agent.requested_skill_name = previous_requested_skill_name
            self.query_one("#chat-view", ChatView).focus_input()

    async def ask_tool_approval(self, tool_use: ToolUseContent) -> str:
        if self._pending_approval is not None:
            raise RuntimeError("Approval request already pending")
        loop = asyncio.get_running_loop()
        future = loop.create_future()
        self._pending_approval = PendingApproval(future=future, tool_use=tool_use)
        self._render_pending_approval_prompt(tool_use)
        return await future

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

    def _resolve_pending_approval_from_chat(self, text: str) -> None:
        pending = self._pending_approval
        if pending is None:
            return
        if text not in {"allow_once", "allow_always_project", "deny"}:
            self.query_one("#chat-view", ChatView).add_message(
                role="system",
                text="Invalid approval reply. Type allow_once, allow_always_project, or deny.",
            )
            return

        self._pending_approval = None
        pending.future.set_result(text)
        self.query_one("#chat-view", ChatView).add_message(role="user", text=text)
        self.query_one("#chat-view", ChatView).add_message(role="system", text="Approval recorded.")

    async def ask_user_question(self, params: ToolInput) -> ToolInput:
        if self._pending_question is not None:
            raise RuntimeError("Question request already pending")
        loop = asyncio.get_running_loop()
        future = loop.create_future()
        self._pending_question = PendingQuestion(future=future, params=params)
        self._render_pending_question_prompt(params)
        return await future

    def _render_pending_question_prompt(self, params: ToolInput) -> None:
        questions = params.get("questions") if isinstance(params, dict) else None
        first_question = questions[0] if isinstance(questions, list) and questions else None
        if not isinstance(first_question, dict):
            self.query_one("#chat-view", ChatView).add_message(
                role="system",
                text="Question requested, but the payload is malformed.",
            )
            return

        lines: list[str] = []
        header = first_question.get("header")
        question_text = first_question.get("question")
        if isinstance(header, str) and header:
            lines.append(header)
        if isinstance(question_text, str) and question_text:
            lines.append(question_text)

        options = first_question.get("options")
        if isinstance(options, list):
            for option in options:
                if not isinstance(option, dict):
                    continue
                label = option.get("label")
                description = option.get("description")
                if not isinstance(label, str) or not label:
                    continue
                if isinstance(description, str) and description:
                    lines.append(f"- {label}: {description}")
                else:
                    lines.append(f"- {label}")

        multi_select = bool(first_question.get("multi_select"))
        lines.append(
            "Reply with comma-separated labels." if multi_select else "Reply with one label."
        )
        self.query_one("#chat-view", ChatView).add_message(role="system", text="\n".join(lines))

    def _resolve_pending_question_from_chat(self, text: str) -> None:
        pending = self._pending_question
        if pending is None:
            return

        params = pending.params
        questions = params.get("questions") if isinstance(params, dict) else None
        first_question = questions[0] if isinstance(questions, list) and questions else None
        options = first_question.get("options") if isinstance(first_question, dict) else None
        if not isinstance(options, list):
            self.query_one("#chat-view", ChatView).add_message(
                role="system",
                text="Question is malformed.",
            )
            return

        allowed_labels = [
            option.get("label")
            for option in options
            if isinstance(option, dict) and isinstance(option.get("label"), str)
        ]
        multi_select = bool(first_question.get("multi_select")) if isinstance(first_question, dict) else False
        selected_labels = [part.strip() for part in text.split(",")] if multi_select else [text]
        selected_labels = [label for label in selected_labels if label]
        result = {"answers": [{"question_index": 0, "selected_labels": selected_labels}]}

        try:
            validate_result(params, result)
        except ValueError:
            self.query_one("#chat-view", ChatView).add_message(
                role="system",
                text=f"Invalid answer. Select from: {', '.join(allowed_labels)}",
            )
            return

        self._pending_question = None
        pending.future.set_result(result)
        self.query_one("#chat-view", ChatView).add_message(role="user", text=text)
        self.query_one("#chat-view", ChatView).add_message(role="system", text="Answer recorded.")

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id != "chat-input":
            return
        text = event.value.strip()
        if not text:
            return
        event.input.value = ""
        self.run_worker(self.handle_prompt_submission(text), exclusive=not self.has_pending_interaction)


class _BootstrapAgent:
    requested_skill_name: str | None = None

    async def events(self, text: str):
        if False:
            yield text


def run_textual_app(
    *,
    agent: Agent | None = None,
    commands: list[SlashCommand],
    cwd: str,
    agent_factory: Callable[[BaichaApp], Agent] | None = None,
) -> None:
    if agent is None and agent_factory is None:
        raise ValueError("run_textual_app requires either an agent or an agent_factory")

    app = BaichaApp(
        agent=agent or cast(Agent, _BootstrapAgent()),
        commands=commands,
        cwd=cwd,
    )
    if agent_factory is not None:
        app.agent = agent_factory(app)
    app.run()
