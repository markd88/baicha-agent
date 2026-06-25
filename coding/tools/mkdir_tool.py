from foundation.tools import ToolInput

from .tool_utils import ensure_absolute_path


class MkdirTool:
    name = "mkdir"
    description = "Create a directory at an absolute path."
    input_schema = {
        "type": "object",
        "properties": {
            "path": {"type": "string"},
            "recursive": {"type": "boolean"},
        },
        "required": ["path"],
    }

    async def invoke(self, tool_input: ToolInput) -> str:
        path = ensure_absolute_path(tool_input["path"])
        recursive = bool(tool_input.get("recursive", True))

        if path.exists() and not path.is_dir():
            raise ValueError(f"Path exists but is not a directory: {path}")

        path.mkdir(parents=recursive, exist_ok=True)
        return f"Created directory: {path}"
