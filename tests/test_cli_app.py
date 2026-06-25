import asyncio
from pathlib import Path
from unittest.mock import patch

import pytest

from agent.agent_events import AgentMessageEvent, AgentProgressEvent, AgentToolEvent
from cli.app import BaichaApp
from cli.command_registry import BUILTIN_COMMANDS
from cli.components.chat.chat_view import ChatView
from cli.components.chat.loading_indicator import LoadingIndicator
from cli.components.chat.message_list import MessageList
from cli.components.editor.editor_tabs import EditorTabs
from cli.components.terminal.terminal_view import TerminalView
from foundation.messages import Message, TextContent, ToolResultContent, ToolUseContent
from textual.widgets import Input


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
async def test_app_applies_message_event_to_chat() -> None:
    app = BaichaApp(agent=IdleAgent(), commands=BUILTIN_COMMANDS, cwd="/tmp/project")

    async with app.run_test() as pilot:
        app.apply_agent_event(
            AgentMessageEvent(
                type="message",
                message=Message(
                    role="assistant",
                    content=[TextContent(type="text", text="hello from assistant")],
                ),
            )
        )
        chat_view = app.query_one("#chat-view", ChatView)
        assert chat_view.query_one("#message-list", MessageList).messages[-1] == (
            "assistant",
            "hello from assistant",
        )


@pytest.mark.asyncio
async def test_app_applies_tool_progress_event_to_terminal() -> None:
    app = BaichaApp(agent=IdleAgent(), commands=BUILTIN_COMMANDS, cwd="/tmp/project")

    async with app.run_test() as pilot:
        app.apply_agent_event(
            AgentProgressEvent(type="progress", phase="tool", tool_name="read_file", status="started")
        )

        terminal_view = app.query_one("#terminal-view", TerminalView)
        assert terminal_view.lines[-1] == ("Running tool: read_file", True)


@pytest.mark.asyncio
async def test_app_applies_read_file_tool_event_to_editor(tmp_path: Path) -> None:
    path = tmp_path / "example.py"
    app = BaichaApp(agent=IdleAgent(), commands=BUILTIN_COMMANDS, cwd="/tmp/project")

    async with app.run_test() as pilot:
        app.apply_agent_event(
            AgentToolEvent(
                type="tool",
                status="completed",
                tool_use=ToolUseContent(
                    type="tool_use",
                    id="tool-1",
                    name="read_file",
                    input={"path": str(path)},
                ),
                result_message=Message(
                    role="tool",
                    content=[
                        ToolResultContent(
                            type="tool_result",
                            tool_use_id="tool-1",
                            content="print('hello')\n",
                        )
                    ],
                ),
            )
        )

        editor = app.query_one("#editor-tabs", EditorTabs)
        assert editor.active_path == str(path)


@pytest.mark.asyncio
async def test_app_shows_and_hides_loading_indicator_for_generation() -> None:
    app = BaichaApp(agent=IdleAgent(), commands=BUILTIN_COMMANDS, cwd="/tmp/project")

    async with app.run_test() as pilot:
        loading_indicator = app.query_one("#loading-indicator", LoadingIndicator)
        assert loading_indicator.display is False

        app.apply_agent_event(AgentProgressEvent(type="progress", phase="thinking"))
        assert loading_indicator.display is True
        assert str(loading_indicator.render()) == "Thinking..."

        app.apply_agent_event(
            AgentMessageEvent(
                type="message",
                message=Message(
                    role="assistant",
                    content=[TextContent(type="text", text="done")],
                ),
            )
        )
        assert loading_indicator.display is False


@pytest.mark.asyncio
async def test_help_slash_command_adds_help_message() -> None:
    app = BaichaApp(agent=IdleAgent(), commands=BUILTIN_COMMANDS, cwd="/tmp/project")

    async with app.run_test() as pilot:
        await app.handle_prompt_submission("/help")
        messages = app.query_one("#message-list", MessageList).messages
        assert any("Available slash commands" in text for _, text in messages)


@pytest.mark.asyncio
async def test_pending_approval_renders_in_chat_and_resolves_from_main_input() -> None:
    app = BaichaApp(agent=IdleAgent(), commands=BUILTIN_COMMANDS, cwd="/tmp/project")

    async with app.run_test() as pilot:
        pending = asyncio.create_task(
            app.ask_tool_approval(
                ToolUseContent(type="tool_use", id="tool-1", name="write_file", input={})
            )
        )
        await pilot.pause()

        assert app.has_pending_interaction is True
        messages = app.query_one("#message-list", MessageList).messages
        assert any("write_file" in text for _, text in messages)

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

        original_messages = list(app.query_one("#message-list", MessageList).messages)
        await app.handle_prompt_submission("maybe")

        assert app.has_pending_interaction is True
        assert pending.done() is False
        messages = app.query_one("#message-list", MessageList).messages
        assert len(messages) > len(original_messages)
        assert any("allow" in text.lower() for _, text in messages[len(original_messages):])

        await app.handle_prompt_submission("deny")
        assert await pending == "deny"
        assert app.has_pending_interaction is False


@pytest.mark.asyncio
async def test_pending_approval_rejects_overlap() -> None:
    app = BaichaApp(agent=IdleAgent(), commands=BUILTIN_COMMANDS, cwd="/tmp/project")

    async with app.run_test() as pilot:
        pending = asyncio.create_task(
            app.ask_tool_approval(
                ToolUseContent(type="tool_use", id="tool-1", name="write_file", input={})
            )
        )
        await pilot.pause()

        with pytest.raises(RuntimeError, match="Approval request already pending"):
            await app.ask_tool_approval(
                ToolUseContent(type="tool_use", id="tool-2", name="str_replace", input={})
            )

        await app.handle_prompt_submission("allow_once")
        assert await pending == "allow_once"


@pytest.mark.asyncio
async def test_pending_question_renders_in_chat_and_accepts_single_select_reply() -> None:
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

        assert app.has_pending_interaction is True
        messages = app.query_one("#message-list", MessageList).messages
        assert any("Pick one?" in text for _, text in messages)

        await app.handle_prompt_submission("A")
        assert await pending == {"answers": [{"question_index": 0, "selected_labels": ["A"]}]}
        assert app.has_pending_interaction is False


@pytest.mark.asyncio
async def test_pending_question_accepts_multi_select_reply() -> None:
    app = BaichaApp(agent=IdleAgent(), commands=BUILTIN_COMMANDS, cwd="/tmp/project")
    params = {
        "questions": [
            {
                "header": "Mode",
                "question": "Pick any",
                "multi_select": True,
                "options": [
                    {"label": "A", "description": "Option A"},
                    {"label": "B", "description": "Option B"},
                    {"label": "C", "description": "Option C"},
                ],
            }
        ]
    }

    async with app.run_test() as pilot:
        pending = asyncio.create_task(app.ask_user_question(params))
        await pilot.pause()

        await app.handle_prompt_submission("A, C")
        assert await pending == {"answers": [{"question_index": 0, "selected_labels": ["A", "C"]}]}
        assert app.has_pending_interaction is False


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

        original_messages = list(app.query_one("#message-list", MessageList).messages)
        await app.handle_prompt_submission("Z")

        assert app.has_pending_interaction is True
        assert pending.done() is False
        messages = app.query_one("#message-list", MessageList).messages
        assert len(messages) > len(original_messages)
        assert any("select" in text.lower() for _, text in messages[len(original_messages):])

        await app.handle_prompt_submission("A")
        assert await pending == {"answers": [{"question_index": 0, "selected_labels": ["A"]}]}
        assert app.has_pending_interaction is False


@pytest.mark.asyncio
async def test_pending_question_rejects_overlap() -> None:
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

        with pytest.raises(RuntimeError, match="Question request already pending"):
            await app.ask_user_question(params)

        await app.handle_prompt_submission("A")
        assert await pending == {"answers": [{"question_index": 0, "selected_labels": ["A"]}]}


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
            app.ask_tool_approval(
                ToolUseContent(type="tool_use", id="tool-1", name="write_file", input={})
            )
        )
        await pilot.pause()

        await app.handle_prompt_submission("normal prompt while blocked")
        assert agent.calls == []
        assert pending.done() is False

        await app.handle_prompt_submission("allow_once")
        assert await pending == "allow_once"

        await app.handle_prompt_submission("normal prompt after resolution")
        assert agent.calls == ["normal prompt after resolution"]


@pytest.mark.asyncio
async def test_on_input_submitted_keeps_waiting_worker_alive_for_approval_reply() -> None:
    app = BaichaApp(agent=IdleAgent(), commands=BUILTIN_COMMANDS, cwd="/tmp/project")

    async with app.run_test() as pilot:
        pending = asyncio.create_task(
            app.ask_tool_approval(
                ToolUseContent(type="tool_use", id="tool-1", name="mkdir", input={})
            )
        )
        await pilot.pause()

        submitted_events: list[Input.Submitted] = []
        original_run_worker = app.run_worker

        def recording_run_worker(*args, **kwargs):
            submitted_events.append(kwargs)
            return original_run_worker(*args, **kwargs)

        with patch.object(app, "run_worker", side_effect=recording_run_worker):
            app.on_input_submitted(
                Input.Submitted(
                    app.query_one("#chat-input", Input),
                    "allow_once",
                )
            )
            await pilot.pause()

        assert await pending == "allow_once"
        assert submitted_events[-1]["exclusive"] is False
        assert app.has_pending_interaction is False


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

    from cli.command_registry import SlashCommand

    commands = BUILTIN_COMMANDS + [SlashCommand(name="review", description="Review code", type="skill")]
    agent = SkillAgent()
    app = BaichaApp(agent=agent, commands=commands, cwd="/tmp/project")

    async with app.run_test() as pilot:
        await app.handle_prompt_submission("/review this diff")
        assert agent.calls == [("/review this diff", "review")]
        assert agent.requested_skill_name is None
