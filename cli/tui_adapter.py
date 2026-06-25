import json
from dataclasses import dataclass
from typing import TypeAlias

from agent.agent_events import AgentEvent, AgentMessageEvent, AgentProgressEvent, AgentToolEvent
from foundation.messages import Message, TextContent, ToolResultContent


TERMINAL_STARTED_TOOL_NAMES = {
    "file_info",
    "glob_search",
    "grep_search",
    "list_files",
    "read_file",
}
TERMINAL_COMPLETED_TOOL_NAMES = {
    "bash",
    "file_info",
    "glob_search",
    "grep_search",
    "list_files",
    "mkdir",
    "move_path",
}
CHAT_ONLY_TOOL_NAMES = {"ask_user_question"}


@dataclass(frozen=True)
class AppendChatMessage:
    role: str
    text: str


@dataclass(frozen=True)
class SetGenerating:
    value: bool
    status_text: str


@dataclass(frozen=True)
class AppendTerminalLine:
    text: str
    muted: bool = False


@dataclass(frozen=True)
class ReplaceTodos:
    items: list[dict]


@dataclass(frozen=True)
class OpenEditorFile:
    path: str
    content: str | None = None


TuiAction: TypeAlias = (
    AppendChatMessage | SetGenerating | AppendTerminalLine | ReplaceTodos | OpenEditorFile
)


def actions_for_event(event: AgentEvent) -> list[TuiAction]:
    if isinstance(event, AgentMessageEvent):
        text = _message_text(event.message)
        return [AppendChatMessage(role=event.message.role, text=text)] if text else []

    if isinstance(event, AgentProgressEvent):
        if event.phase == "thinking":
            status_text = "Streaming..." if event.snapshot is not None else "Thinking..."
            return [SetGenerating(value=True, status_text=status_text)]
        if (
            event.phase == "tool"
            and event.tool_name in TERMINAL_STARTED_TOOL_NAMES
            and event.status == "started"
        ):
            return [AppendTerminalLine(text=f"Running tool: {event.tool_name}", muted=True)]
        return []

    if isinstance(event, AgentToolEvent):
        tool_name = event.tool_use.name
        if tool_name == "todo_write":
            todos = _todos_from_result(event.result_message)
            return [ReplaceTodos(items=todos)] if todos is not None else []
        if tool_name == "read_file":
            path = event.tool_use.input.get("path")
            content = _tool_result_text(event.result_message)
            if isinstance(path, str):
                return [OpenEditorFile(path=path, content=content)]
            return []
        if tool_name in {"write_file", "str_replace", "apply_patch"}:
            path = event.tool_use.input.get("path")
            if isinstance(path, str):
                return [OpenEditorFile(path=path)]
            return []
        if tool_name in CHAT_ONLY_TOOL_NAMES:
            return []
        if event.status == "completed" and tool_name in TERMINAL_COMPLETED_TOOL_NAMES:
            return [AppendTerminalLine(text=f"Tool {tool_name} completed", muted=True)]
        return []

    return []


def _message_text(message: Message) -> str:
    return "\n".join(block.text for block in message.content if isinstance(block, TextContent))


def _tool_result_text(message: Message | None) -> str | None:
    if message is None:
        return None
    result = next((block for block in message.content if isinstance(block, ToolResultContent)), None)
    return None if result is None else result.content


def _todos_from_result(message: Message | None) -> list[dict] | None:
    result_text = _tool_result_text(message)
    if result_text is None:
        return None
    try:
        payload = json.loads(result_text)
    except json.JSONDecodeError:
        return None
    todos = payload.get("data", {}).get("todos")
    return todos if isinstance(todos, list) else None
