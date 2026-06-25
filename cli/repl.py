from agent.agent import Agent
from foundation.messages import Message, TextContent


def render_assistant_message(message: Message) -> str:
    parts = [block.text for block in message.content if isinstance(block, TextContent)]
    return "\n".join(parts)


async def run_repl(agent: Agent) -> None:
    while True:
        user_text = input("> ").strip()
        if not user_text:
            continue
        if user_text == "/exit":
            return

        message = await agent.run(user_text)
        output = render_assistant_message(message)
        if output:
            print(output)
