from textual.app import ComposeResult
from textual.widgets import Markdown, Static


class MessageItem(Static):
    def __init__(self, *, role: str, text: str, **kwargs):
        super().__init__(**kwargs)
        self.role = role
        self.text = text

    def compose(self) -> ComposeResult:
        yield Markdown(self.text)
