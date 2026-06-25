from foundation.tools import ToolInput

class WriteFileTool:
    name = "write_file"
    description = "Write text content to a file"
    input_schema = {
        "type": "object",
        "properties": {
            "path": {"type": "string"},
            "content": {"type": "string"},
        },
        "required": ["path", "content"],
    }

    async def invoke(self, tool_input: ToolInput) -> str:
        path = tool_input["path"]
        content = tool_input["content"]

        with open(path, "w") as f:
            f.write(content)

        return "OK"
