from hashlib import sha1
from pathlib import Path

from textual.app import ComposeResult
from textual.css.query import NoMatches
from textual.widgets import TabPane, TabbedContent

from .code_view import CodeView


class EditorTab(TabPane):
    def __init__(self, *, path: str, **kwargs):
        super().__init__(title=Path(path).name, **kwargs)
        self.path = path
        self._pending_text: str | None = None

    def compose(self) -> ComposeResult:
        yield CodeView()

    def on_mount(self) -> None:
        self.update_text(self._pending_text)

    def update_text(self, file_text: str | None = None) -> None:
        if file_text is None:
            file_text = Path(self.path).read_text(encoding="utf-8")
        self._pending_text = file_text
        if self.is_mounted:
            self.query_one(CodeView).update_code(file_text, file_path=self.path)


class EditorTabs(TabbedContent):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.open_paths: list[str] = []
        self.active_path: str | None = None
        self._panes_by_path: dict[str, EditorTab] = {}

    def on_mount(self) -> None:
        if self.get_pane("welcome") is None:
            self.add_pane(TabPane("Welcome", CodeView(id="code-view"), id="welcome"))
            self.active = "welcome"

    def get_pane(self, pane_id: str | None) -> TabPane | None:
        if not pane_id:
            return None
        if self.is_mounted:
            try:
                return super().get_pane(pane_id)
            except NoMatches:
                return None
        return next((pane for pane in self._panes_by_path.values() if pane.id == pane_id), None)

    def open_file(self, path: str, file_text: str | None = None) -> None:
        pane = self._panes_by_path.get(path)
        if pane is None:
            pane = EditorTab(path=path, id=self._pane_id(path))
            self._panes_by_path[path] = pane
            self.open_paths.append(path)
        if self.is_mounted and self.get_pane(pane.id) is None:
            self.add_pane(pane)
        pane.update_text(file_text)
        if self.is_mounted:
            self.active = pane.id or self._pane_id(path)
        self.active_path = path

    def _pane_id(self, path: str) -> str:
        digest = sha1(path.encode("utf-8")).hexdigest()[:12]
        return f"editor-{digest}"
