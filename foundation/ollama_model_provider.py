import json
from collections.abc import AsyncGenerator
from dataclasses import dataclass

import httpx

from .messages import Message, TextContent, ToolResultContent, ToolUseContent
from .model_provider import ModelContext, ModelProvider


@dataclass
class OllamaModelProvider(ModelProvider):
    model_name: str
    base_url: str = "http://localhost:11434"

    async def invoke(self, context: ModelContext) -> Message:
        messages = self._to_ollama_messages(context)

        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.base_url}/api/chat",
                json={
                    "model": self._resolve_model_name(context),
                    "messages": messages,
                    "stream": False,
                },
                timeout=120,
            )
            # TODO: Include response.text in raised errors so Ollama failures are easier to debug.
            response.raise_for_status()
            data = response.json()

        text = data["message"]["content"]

        return Message(
            role="assistant",
            content=[
                TextContent(type="text", text=text),
            ],
        )

    async def stream(self, context: ModelContext) -> AsyncGenerator[Message]:
        yield await self.invoke(context)

    def _to_ollama_messages(self, context: ModelContext) -> list[dict[str, str]]:
        messages: list[dict[str, str]] = []

        if context.prompt:
            messages.append(
                {
                    "role": "system",
                    "content": context.prompt,
                }
            )

        for message in context.messages:
            messages.append(
                {
                    "role": message.role,
                    "content": self._render_message_content(message),
                }
            )

        return messages

    def _render_message_content(self, message: Message) -> str:
        parts: list[str] = []

        for content in message.content:
            if isinstance(content, TextContent):
                parts.append(content.text)
            elif isinstance(content, ToolResultContent):
                parts.append(content.content)
            elif isinstance(content, ToolUseContent):
                # TODO: Map internal tool-use blocks to Ollama's native tool-calling format.
                parts.append(
                    f"Tool call: {content.name} {json.dumps(content.input, ensure_ascii=False)}"
                )

        return "\n".join(parts)

    def _resolve_model_name(self, context: ModelContext) -> str:
        if context.options and context.options.model:
            return context.options.model
        return self.model_name
