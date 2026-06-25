import asyncio

from foundation.tools import ToolInput

class BashTool:
    name = "bash"
    description = "Run a shell command"
    input_schema = {
        "type": "object",
        "properties": {
            "command": {"type": "string"},
        },
        "required": ["command"],
    }

    async def invoke(self, tool_input: ToolInput) -> str:
        command = tool_input["command"]

        process = await asyncio.create_subprocess_shell(
            command,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

        stdout, stderr = await process.communicate()

        if process.returncode != 0:
            raise RuntimeError(stderr.decode())
        
        return stdout.decode()