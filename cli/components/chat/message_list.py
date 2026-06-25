from textual.app import ComposeResult
from textual.containers import VerticalScroll

from .message_item import MessageItem


class MessageList(VerticalScroll):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.messages: list[tuple[str, str]] = []

    def compose(self) -> ComposeResult:
        for role, text in self.messages:
            yield MessageItem(role=role, text=text)

    def add_message(self, *, role: str, text: str) -> None:
        self.messages.append((role, text))
        if self.is_mounted:
            self.mount(MessageItem(role=role, text=text))
            self.scroll_end(animate=False)
