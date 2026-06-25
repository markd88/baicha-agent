from pathlib import Path

import pytest
from textual.app import App, ComposeResult

from cli.components.chat.chat_input import ChatInput
from cli.components.chat.chat_view import ChatView
from cli.components.chat.loading_indicator import LoadingIndicator
from cli.components.chat.message_list import MessageList
from cli.components.editor.editor_tabs import EditorTab, EditorTabs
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


class ChatHostApp(App[None]):
    def compose(self) -> ComposeResult:
        yield ChatView(id="chat-view")


class MessageListHostApp(App[None]):
    def __init__(self) -> None:
        super().__init__()
        self.message_list = MessageList()
        self.message_list.add_message(role="assistant", text="hello")

    def compose(self) -> ComposeResult:
        yield self.message_list


class TerminalHostApp(App[None]):
    def __init__(self) -> None:
        super().__init__()
        self.terminal_view = TerminalView()
        self.terminal_view.write("$ pwd")
        self.terminal_view.write("/tmp/project", muted=True)

    def compose(self) -> ComposeResult:
        yield self.terminal_view


@pytest.mark.asyncio
async def test_chat_view_composes_message_list_loading_indicator_and_input() -> None:
    app = ChatHostApp()

    async with app.run_test() as pilot:
        chat_view = app.query_one(ChatView)
        loading_indicator = chat_view.query_one(LoadingIndicator)

        assert chat_view.query_one(MessageList)
        assert str(loading_indicator.render()) == "Thinking…"
        assert chat_view.query_one(ChatInput)


@pytest.mark.asyncio
async def test_message_list_renders_messages_added_before_mount() -> None:
    app = MessageListHostApp()

    async with app.run_test() as pilot:
        message_list = app.query_one(MessageList)

        assert len(message_list.children) == 1


@pytest.mark.asyncio
async def test_terminal_view_renders_lines_added_before_mount() -> None:
    app = TerminalHostApp()

    async with app.run_test() as pilot:
        terminal_view = app.query_one(TerminalView)

        assert len(terminal_view.children) == 2


def test_editor_tabs_open_file_tracks_active_path(tmp_path: Path) -> None:
    path = tmp_path / "example.py"
    path.write_text("print('hello')\n")

    tabs = EditorTabs()
    tabs.open_file(str(path))

    pane_id = tabs._pane_id(str(path))

    assert tabs.active_path == str(path)
    assert str(path) in tabs.open_paths
    assert isinstance(tabs.get_pane(pane_id), EditorTab)
