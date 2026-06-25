import asyncio
import os
from pathlib import Path

from agent.agent import Agent
from community.openai_compatible import OpenAICompatibleModelProvider
from foundation.model import Model


def load_env_file() -> None:
    env_path = Path(__file__).resolve().parents[1] / ".env"
    if not env_path.exists():
        return

    for line in env_path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


async def main():
    load_env_file()
    api_key = os.environ["OPENAI_API_KEY"]

    provider = OpenAICompatibleModelProvider(
        api_key=api_key,
        base_url=os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1"),
        default_model=os.environ.get("OPENAI_MODEL", "gpt-4o-mini"),
    )

    model = Model(name="openai-compatible", provider=provider)
    agent = Agent(model=model, prompt="You are a helpful coding agent. Keep answers short.")

    result = await agent.run("Say hello in one short sentence.")

    print("FINAL RESULT:")
    print(result)
    print()

    print("MESSAGE HISTORY:")
    for message in agent.messages:
        print(message)


if __name__ == "__main__":
    asyncio.run(main())
