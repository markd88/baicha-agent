from textual.widgets import Static


class LoadingIndicator(Static):
    def on_mount(self) -> None:
        self.update("Thinking…")
        self.display = False
