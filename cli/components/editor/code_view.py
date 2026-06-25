from textual.widgets import TextArea


class CodeView(TextArea):
    def __init__(self, **kwargs):
        super().__init__(text="", language="python", **kwargs)
        self.file_path: str | None = None

    def update_code(self, code: str, file_path: str | None = None) -> None:
        self.load_text(code)
        self.file_path = file_path
