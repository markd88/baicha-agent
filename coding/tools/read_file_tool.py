from foundation.tools import ToolInput

class ReadFileTool:
    name = "read_file"
    description = "Read a file from disk"
    input_schema = {
        "type": "object",
        "properties": {
            "path": {"type": "string"},
        },
        "required": ["path"],
    }

    async def invoke(self, tool_input: ToolInput) -> str:
        path = tool_input["path"]
        with open(path, "r") as f:
            return f.read()