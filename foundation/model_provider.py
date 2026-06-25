import asyncio
from collections.abc import AsyncGenerator
from dataclasses import dataclass
from typing import Protocol

from .messages import Message
from .model_options import ModelOptions
from .tools import Tool


@dataclass
class ModelContext:
    prompt: str
    messages: list[Message]
    tools: list[Tool] | None = None
    options: ModelOptions | None = None
    cancel_event: asyncio.Event | None = None


class ModelProvider(Protocol):
    async def invoke(self, context: ModelContext) -> Message:
        ...

    def stream(self, context: ModelContext) -> AsyncGenerator[Message]:
        ...