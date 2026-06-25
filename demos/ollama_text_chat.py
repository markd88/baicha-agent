import asyncio

from agent.agent import Agent
from foundation.model import Model
from foundation.ollama_model_provider import OllamaModelProvider


async def main():
    # TODO: Accept model name and prompt from CLI args instead of hardcoding them here.
    provider = OllamaModelProvider(model_name="qwen2:7b")

    model = Model(
        name="ollama",
        provider=provider,
    )

    agent = Agent(
        model=model,
        prompt="You are a helpful coding agent. Keep answers short.",
    )

    result = await agent.run("Say hello in one short sentence.")

    print("FINAL RESULT:")
    print(result)
    print()

    print("MESSAGE HISTORY:")
    for message in agent.messages:
        print(message)


if __name__ == "__main__":
    asyncio.run(main())
