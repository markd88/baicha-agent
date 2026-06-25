from dataclasses import dataclass

from textual.widgets import Static


@dataclass(frozen=True)
class TodoItem:
    id: str
    content: str
    status: str


class TodoListView(Static):
    def __init__(self, **kwargs):
        super().__init__("(No TODO found)", **kwargs)
        self.items: list[TodoItem] = []

    def update_items(self, items: list[dict]) -> None:
        self.items = [TodoItem(**item) for item in items]
        if not self.items:
            self.update("(No TODO found)")
            return

        lines: list[str] = []
        for item in self.items:
            marker = "[ ]"
            if item.status == "in_progress":
                marker = "[•]"
            elif item.status == "completed":
                marker = "[x]"
            lines.append(f"{marker} {item.content}")
        self.update("\n".join(lines))
