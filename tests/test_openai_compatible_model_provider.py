import pytest

from community.openai_compatible.openai_compatible_model_provider import OpenAICompatibleModelProvider
from foundation.messages import Message, TextContent, ThinkingContent, TokenUsage, ToolUseContent
from foundation.model_options import ModelOptions
from foundation.model_provider import ModelContext
from coding.tools.read_file_tool import ReadFileTool


class FakeResponse:
    def __init__(self, status_code: int, json_data: dict | None = None, text: str = ""):
        self.status_code = status_code
        self._json_data = json_data or {}
        self.text = text

    def json(self) -> dict:
        return self._json_data


class FakeAsyncClient:
    def __init__(self, response: FakeResponse):
        self.response = response
        self.calls: list[dict] = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    async def post(self, url: str, headers: dict, json: dict, timeout: int):
        self.calls.append(
            {
                "url": url,
                "headers": headers,
                "json": json,
                "timeout": timeout,
            }
        )
        return self.response


@pytest.mark.asyncio
async def test_openai_compatible_provider_invoke_parses_thinking_text_tool_calls_and_usage(monkeypatch):
    response = FakeResponse(
        200,
        {
            "choices": [
                {
                    "message": {
                        "reasoning_content": "thinking",
                        "content": "done",
                        "tool_calls": [
                            {
                                "id": "call-1",
                                "type": "function",
                                "function": {
                                    "name": "read_file",
                                    "arguments": '{"path": "a.txt"}',
                                },
                            }
                        ],
                    }
                }
            ],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
        },
    )
    fake_client = FakeAsyncClient(response)

    monkeypatch.setattr(
        "community.openai_compatible.openai_compatible_model_provider.httpx.AsyncClient",
        lambda *args, **kwargs: fake_client,
    )

    provider = OpenAICompatibleModelProvider(api_key="secret", default_model="gpt-4o-mini")
    context = ModelContext(
        prompt="system",
        messages=[],
        tools=[ReadFileTool()],
        options=ModelOptions(temperature=0.2),
    )

    result = await provider.invoke(context)

    assert result == Message(
        role="assistant",
        content=[
            ThinkingContent(type="thinking", thinking="thinking"),
            TextContent(type="text", text="done"),
            ToolUseContent(
                type="tool_use",
                id="call-1",
                name="read_file",
                input={"path": "a.txt"},
            ),
        ],
        usage=TokenUsage(prompt_tokens=10, completion_tokens=5, total_tokens=15),
    )
    assert fake_client.calls[0]["json"]["model"] == "gpt-4o-mini"
    assert fake_client.calls[0]["json"]["temperature"] == 0.2


@pytest.mark.asyncio
async def test_openai_compatible_provider_invoke_falls_back_for_invalid_tool_json(monkeypatch):
    response = FakeResponse(
        200,
        {
            "choices": [
                {
                    "message": {
                        "content": "working",
                        "tool_calls": [
                            {
                                "id": "call-1",
                                "type": "function",
                                "function": {
                                    "name": "read_file",
                                    "arguments": "{bad json",
                                },
                            }
                        ],
                    }
                }
            ]
        },
    )
    fake_client = FakeAsyncClient(response)

    monkeypatch.setattr(
        "community.openai_compatible.openai_compatible_model_provider.httpx.AsyncClient",
        lambda *args, **kwargs: fake_client,
    )

    provider = OpenAICompatibleModelProvider(api_key="secret", default_model="gpt-4o-mini")
    context = ModelContext(prompt="system", messages=[], tools=[ReadFileTool()])

    result = await provider.invoke(context)

    assert result == Message(
        role="assistant",
        content=[
            TextContent(type="text", text="working"),
            ToolUseContent(
                type="tool_use",
                id="call-1",
                name="read_file",
                input={},
            ),
        ],
    )


@pytest.mark.asyncio
async def test_openai_compatible_provider_invoke_raises_with_response_text(monkeypatch):
    response = FakeResponse(401, text="bad key")
    fake_client = FakeAsyncClient(response)

    monkeypatch.setattr(
        "community.openai_compatible.openai_compatible_model_provider.httpx.AsyncClient",
        lambda *args, **kwargs: fake_client,
    )

    provider = OpenAICompatibleModelProvider(api_key="secret", default_model="gpt-4o-mini")
    context = ModelContext(prompt="", messages=[])

    with pytest.raises(RuntimeError, match="401: bad key"):
        await provider.invoke(context)


@pytest.mark.asyncio
async def test_openai_compatible_provider_requires_model():
    provider = OpenAICompatibleModelProvider(api_key="secret")

    with pytest.raises(ValueError, match="requires a model"):
        await provider.invoke(ModelContext(prompt="", messages=[]))


@pytest.mark.asyncio
async def test_openai_compatible_provider_prefers_model_from_typed_options(monkeypatch):
    response = FakeResponse(200, {"choices": [{"message": {"content": "done"}}]})
    fake_client = FakeAsyncClient(response)

    monkeypatch.setattr(
        "community.openai_compatible.openai_compatible_model_provider.httpx.AsyncClient",
        lambda *args, **kwargs: fake_client,
    )

    provider = OpenAICompatibleModelProvider(api_key="secret", default_model="default-model")
    context = ModelContext(
        prompt="system",
        messages=[],
        options=ModelOptions(model="override-model"),
    )

    await provider.invoke(context)

    assert fake_client.calls[0]["json"]["model"] == "override-model"
