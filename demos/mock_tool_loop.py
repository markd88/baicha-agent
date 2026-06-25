import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory

from agent.agent import Agent
from coding.tools.read_file_tool import ReadFileTool
from foundation.messages import Message, TextContent, ToolUseContent
from foundation.mock_model_provider import MockModelProvider
from foundation.model import Model


async def main():
    with TemporaryDirectory() as temp_dir:
        file_path = Path(temp_dir) / "tool-result.txt"
        file_path.write_text("tool result text")

        first_response = Message(
            role="assistant",
            content=[
                ToolUseContent(
                    type="tool_use",
                    id="tool-call-1",
                    name="read_file",
                    input={"path": str(file_path)},
                ),
            ],
        )

        final_response = Message(
            role="assistant",
            content=[
                TextContent(type="text", text="finished"),
            ],
        )

        provider = MockModelProvider(
            responses=[first_response, final_response],
        )

        model = Model(
            name="mock-model",
            provider=provider,
        )

        agent = Agent(
            model=model,
            prompt="You are a helpful coding agent.",
            tools=[ReadFileTool()],
        )

        result = await agent.run("read the file")

        print("FINAL RESULT:")
        print(result)
        print()

        print("MESSAGE HISTORY:")
        for message in agent.messages:
            print(message)
        print()

        print("MODEL CALLS:")
        for call in provider.calls:
            print(call)


if __name__ == "__main__":
    asyncio.run(main())
