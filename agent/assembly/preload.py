from pathlib import Path

from foundation.messages import Message, TextContent


def load_agents_preload_messages(cwd: Path) -> list[Message]:
    agents_file = cwd / "AGENTS.md"
    if not agents_file.is_file():
        return []

    agents_content = agents_file.read_text()
    return [
        Message(
            role="user",
            content=[
                TextContent(
                    type="text",
                    text=(
                        "> The `AGENTS.md` file has been automatically loaded. Here is the content:\n\n"
                        + agents_content
                    ),
                )
            ],
        )
    ]
