from foundation.tools import ToolInput

from .tool_utils import ensure_absolute_path, ensure_existing_path


class MovePathTool:
    name = "move_path"
    description = "Move or rename a file or directory between absolute paths."
    input_schema = {
        "type": "object",
        "properties": {
            "from": {"type": "string"},
            "to": {"type": "string"},
        },
        "required": ["from", "to"],
    }

    async def invoke(self, tool_input: ToolInput) -> str:
        source = ensure_existing_path(tool_input["from"])
        target = ensure_absolute_path(tool_input["to"])

        if source == target:
            raise ValueError(f"Source and destination must be different: {source}")
        if target.exists():
            raise ValueError(f"Destination already exists: {target}")
        if not target.parent.exists():
            raise ValueError(f"Destination parent does not exist: {target.parent}")

        source.rename(target)
        return f"Moved path from {source} to {target}"
