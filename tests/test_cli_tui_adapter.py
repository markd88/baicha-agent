import json

from agent.agent_events import AgentMessageEvent, AgentProgressEvent, AgentToolEvent
from cli.tui_adapter import (
    AppendChatMessage,
    AppendTerminalLine,
    OpenEditorFile,
    ReplaceTodos,
    SetGenerating,
    actions_for_event,
)
from foundation.messages import Message, TextContent, ToolResultContent, ToolUseContent


def test_actions_for_message_event_emits_chat_append() -> None:
    actions = actions_for_event(
        AgentMessageEvent(
            type="message",
            message=Message(
                role="assistant",
                content=[TextContent(type="text", text="hello")],
            ),
        )
    )

    assert actions == [AppendChatMessage(role="assistant", text="hello")]


def test_actions_for_progress_event_emits_generating_state() -> None:
    actions = actions_for_event(AgentProgressEvent(type="progress", phase="thinking"))

    assert actions == [SetGenerating(value=True, status_text="Thinking...")]


def test_actions_for_todo_write_emits_replace_todos() -> None:
    payload = json.dumps(
        {
            "ok": True,
            "data": {
                "todos": [
                    {"id": "1", "content": "first", "status": "pending"},
                ]
            },
        }
    )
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


def test_actions_for_tool_progress_emits_terminal_line_for_streamed_tools() -> None:
    actions = actions_for_event(
        AgentProgressEvent(type="progress", phase="tool", tool_name="read_file", status="started")
    )

    assert actions == [AppendTerminalLine(text="Running tool: read_file", muted=True)]


def test_actions_for_tool_progress_skips_started_line_for_approval_gated_tools() -> None:
    actions = actions_for_event(
        AgentProgressEvent(type="progress", phase="tool", tool_name="mkdir", status="started")
    )

    assert actions == []


def test_actions_for_completed_ask_user_question_emits_no_terminal_line() -> None:
    actions = actions_for_event(
        AgentToolEvent(
            type="tool",
            status="completed",
            tool_use=ToolUseContent(type="tool_use", id="tool-3", name="ask_user_question", input={}),
            result_message=Message(
                role="tool",
                content=[
                    ToolResultContent(
                        type="tool_result",
                        tool_use_id="tool-3",
                        content='{"answers": [{"question_index": 0, "selected_labels": ["A"]}]}',
                    )
                ],
            ),
        )
    )

    assert actions == []


def test_actions_for_completed_read_file_opens_editor_with_content() -> None:
    actions = actions_for_event(
        AgentToolEvent(
            type="tool",
            status="completed",
            tool_use=ToolUseContent(
                type="tool_use",
                id="tool-2",
                name="read_file",
                input={"path": "/tmp/example.py"},
            ),
            result_message=Message(
                role="tool",
                content=[
                    ToolResultContent(
                        type="tool_result",
                        tool_use_id="tool-2",
                        content="print('hello')\n",
                    )
                ],
            ),
        )
    )

    assert actions == [OpenEditorFile(path="/tmp/example.py", content="print('hello')\n")]
