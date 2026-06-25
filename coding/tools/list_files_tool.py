from pathlib import Path

from foundation.tools import ToolInput

from .tool_utils import ensure_directory_path, truncate_text

DEFAULT_LIMIT = 200
DEFAULT_MAX_CHARS = 12000
DEFAULT_MAX_DEPTH = 3


class ListFilesTool:
    name = "list_files"
    description = "List files and directories from an absolute path, with optional recursion."
    input_schema = {
        "type": "object",
        "properties": {
            "path": {"type": "string"},
            "recursive": {"type": "boolean"},
            "max_depth": {"type": "integer"},
            "limit": {"type": "integer"},
            "max_chars": {"type": "integer"},
        },
        "required": ["path"],
    }

    async def invoke(self, tool_input: ToolInput) -> str:
        root = ensure_directory_path(tool_input["path"])
        recursive = bool(tool_input.get("recursive", False))
        max_depth = tool_input.get("max_depth")
        limit = int(tool_input.get("limit", DEFAULT_LIMIT))
        max_chars = int(tool_input.get("max_chars", DEFAULT_MAX_CHARS))

        if recursive:
            depth_limit = DEFAULT_MAX_DEPTH if max_depth is None else int(max_depth)
        else:
            depth_limit = 0

        entries = self._walk(root, depth_limit)
        shown_entries = entries[:limit]
        body, text_truncated = truncate_text("\n".join(shown_entries), max_chars)
        truncated = text_truncated or len(shown_entries) < len(entries)

        summary = (
            f"Listed {len(shown_entries)} of {len(entries)} entries under {root}"
            if len(shown_entries) < len(entries)
            else f"Listed {len(entries)} entries under {root}"
        )
        if not body:
            return summary
        return f"{summary}\n{body}"

    def _walk(self, root: Path, max_depth: int) -> list[str]:
        entries: list[str] = []

        def visit(directory: Path, depth: int, prefix: str = "") -> None:
            for item in sorted(directory.iterdir(), key=lambda path: path.name):
                relative_path = f"{prefix}/{item.name}" if prefix else item.name
                entry = f"{relative_path}/" if item.is_dir() else relative_path
                entries.append(entry)

                if item.is_dir() and depth < max_depth:
                    visit(item, depth + 1, relative_path)

        visit(root, 0)
        return entries
