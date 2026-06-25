import glob
from pathlib import Path

from foundation.tools import ToolInput

from .tool_utils import ensure_directory_path, truncate_text

DEFAULT_LIMIT = 200
DEFAULT_MAX_CHARS = 12000


class GlobSearchTool:
    name = "glob_search"
    description = "Find files matching a glob pattern under an absolute directory."
    input_schema = {
        "type": "object",
        "properties": {
            "path": {"type": "string"},
            "pattern": {"type": "string"},
            "limit": {"type": "integer"},
            "max_chars": {"type": "integer"},
        },
        "required": ["path", "pattern"],
    }

    async def invoke(self, tool_input: ToolInput) -> str:
        root = ensure_directory_path(tool_input["path"])
        pattern = tool_input["pattern"]
        limit = int(tool_input.get("limit", DEFAULT_LIMIT))
        max_chars = int(tool_input.get("max_chars", DEFAULT_MAX_CHARS))

        matches = self._find_matches(root, pattern)
        shown_matches = matches[:limit]
        body, text_truncated = truncate_text("\n".join(shown_matches), max_chars)
        truncated = text_truncated or len(shown_matches) < len(matches)

        summary = (
            f"Found {len(shown_matches)} of {len(matches)} files matching {pattern}"
            if len(shown_matches) < len(matches)
            else f"Found {len(matches)} files matching {pattern}"
        )
        if not body:
            return summary
        return f"{summary}\n{body}"

    def _find_matches(self, root: Path, pattern: str) -> list[str]:
        try:
            matches = glob.glob(pattern, root_dir=str(root), recursive=True)
        except Exception as error:
            raise RuntimeError(f"glob_search failed for pattern {pattern}: {error}") from error

        return sorted(str(root / match) for match in matches)
