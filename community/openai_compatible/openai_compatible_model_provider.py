import json
from collections.abc import AsyncGenerator
from dataclasses import dataclass

import httpx

from foundation.messages import Message
from foundation.model_provider import ModelContext, ModelProvider

from .stream_utils import StreamAccumulator
from .utils import build_request_payload, parse_assistant_message


@dataclass
class OpenAICompatibleModelProvider(ModelProvider):
    api_key: str
    base_url: str = "https://api.openai.com/v1"
    default_model: str | None = None

    async def invoke(self, context: ModelContext) -> Message:
        payload = build_request_payload(
            context_messages=context.messages,
            prompt=context.prompt,
            tools=context.tools,
            options=context.options,
        )
        payload["model"] = self._resolve_model(context)

        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.base_url}/chat/completions",
                headers=self._headers(),
                json=payload,
                timeout=120,
            )
            if response.status_code >= 400:
                raise RuntimeError(
                    f"OpenAI-compatible error {response.status_code}: {response.text}"
                )
            data = response.json()

        message = data["choices"][0]["message"]
        return parse_assistant_message(message, usage=data.get("usage"))

    async def stream(self, context: ModelContext) -> AsyncGenerator[Message]:
        payload = build_request_payload(
            context_messages=context.messages,
            prompt=context.prompt,
            tools=context.tools,
            options=context.options,
        )
        payload["model"] = self._resolve_model(context)
        payload["stream"] = True
        payload["stream_options"] = {"include_usage": True}

        accumulator = StreamAccumulator()

        async with httpx.AsyncClient(timeout=120) as client:
            async with client.stream(
                "POST",
                f"{self.base_url}/chat/completions",
                headers=self._headers(),
                json=payload,
            ) as response:
                if response.status_code >= 400:
                    text = await response.aread()
                    raise RuntimeError(
                        f"OpenAI-compatible error {response.status_code}: {text.decode()}"
                    )

                async for line in response.aiter_lines():
                    if not line.startswith("data: "):
                        continue

                    data = line[6:]
                    if data == "[DONE]":
                        break

                    chunk = json.loads(data)
                    accumulator.push(chunk)
                    yield accumulator.snapshot()

        yield accumulator.snapshot(final=True)

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    def _resolve_model(self, context: ModelContext) -> str:
        if context.options and context.options.model:
            return context.options.model
        if self.default_model:
            return self.default_model
        raise ValueError("OpenAI-compatible provider requires a model in options or default_model")
