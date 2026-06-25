from textual.app import ComposeResult
from textual.containers import VerticalScroll
from textual.widgets import Static


class TerminalView(VerticalScroll):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.lines: list[tuple[str, bool]] = []

    def compose(self) -> ComposeResult:
        for text, muted in self.lines:
            classes = "muted" if muted else ""
            yield Static(text, classes=classes)

    def write(self, text: str, muted: bool = False) -> None:
        self.lines.append((text, muted))
        if self.is_mounted:
            classes = "muted" if muted else ""
            self.mount(Static(text, classes=classes))
            self.scroll_end(animate=False)
