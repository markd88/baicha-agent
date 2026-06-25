from foundation.tools import ToolInput

from .tool_utils import ensure_existing_file_path


class StrReplaceTool:
    name = "str_replace"
    description = "Replace occurrences of a substring in a file. Make sure the old string is unique in the file."
    input_schema = {
        "type": "object",
        "properties": {
            "path": {"type": "string"},
            "old": {"type": "string"},
            "new": {"type": "string"},
            "count": {"type": "integer"},
        },
        "required": ["path", "old", "new"],
    }

    async def invoke(self, tool_input: ToolInput) -> str:
        path = ensure_existing_file_path(tool_input["path"])
        old = tool_input["old"]
        new = tool_input["new"]
        count = tool_input.get("count")

        if old == "":
            raise ValueError("`old` must be a non-empty string.")

        text = path.read_text()

        if count is not None:
            count = int(count)
            if count < 0:
                raise ValueError("`count` must be a non-negative integer.")
            if count == 0:
                return f"No replacements requested (count=0) in {path}"

        replacements = text.count(old) if count is None else min(text.count(old), count)
        if replacements == 0:
            raise ValueError(f"No occurrences of 'old' found in {path}.")

        updated = text.replace(old, new) if count is None else text.replace(old, new, count)
        path.write_text(updated)

        return f"Replaced {replacements} occurrence(s) in {path}"
