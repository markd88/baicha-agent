import asyncio
from collections.abc import AsyncGenerator
from dataclasses import dataclass

from .messages import Message
from .model_options import ModelOptions
from .model_provider import ModelContext, ModelProvider
from .tools import Tool


@dataclass
class Model:
    name: str
    provider: ModelProvider

    async def invoke(
        self,
        prompt: str,
        messages: list[Message],
        tools: list[Tool] | None = None,
        options: ModelOptions | None = None,
        cancel_event: asyncio.Event | None = None,
    ) -> Message:
        context = ModelContext(
            prompt=prompt,
            messages=messages,
            tools=tools,
            options=options,
            cancel_event=cancel_event,
        )
        return await self.provider.invoke(context)

    def stream(
        self,
        prompt: str,
        messages: list[Message],
        tools: list[Tool] | None = None,
        options: ModelOptions | None = None,
        cancel_event: asyncio.Event | None = None,
    ) -> AsyncGenerator[Message]:
        context = ModelContext(
            prompt=prompt,
            messages=messages,
            tools=tools,
            options=options,
            cancel_event=cancel_event,
        )
        return self.provider.stream(context)