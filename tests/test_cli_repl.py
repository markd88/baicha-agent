import pytest

from foundation.messages import Message, TextContent
from cli.repl import render_assistant_message, run_repl


class StubAgent:
    def __init__(self) -> None:
        self.calls: list[str] = []

    async def run(self, text: str) -> Message:
        self.calls.append(text)
        return Message(
            role="assistant",
            content=[TextContent(type="text", text=f"reply: {text}")],
        )


def test_render_assistant_message_joins_text_blocks() -> None:
    message = Message(
        role="assistant",
        content=[
            TextContent(type="text", text="hello"),
            TextContent(type="text", text="world"),
        ],
    )

    assert render_assistant_message(message) == "hello\nworld"


@pytest.mark.asyncio
async def test_run_repl_ignores_blank_input_and_exits_on_exit(monkeypatch, capsys) -> None:
    agent = StubAgent()
    inputs = iter(["", "hello", "/exit"])
    monkeypatch.setattr("builtins.input", lambda prompt="": next(inputs))

    await run_repl(agent)

    assert agent.calls == ["hello"]
    assert "reply: hello" in capsys.readouterr().out
