import pytest

from foundation.messages import Message, TextContent
from foundation.model_options import ModelOptions
from foundation.model_provider import ModelContext
from foundation.mock_model_provider import MockModelProvider


@pytest.mark.asyncio
async def test_mock_model_provider_returns_fixed_message():
    expected = Message(
        role="assistant",
        content=[
            TextContent(type="text", text="hello from mock provider"),
        ],
    )
    provider = MockModelProvider(responses=[expected])

    context = ModelContext(
        prompt="test prompt",
        messages=[],
        tools=None,
        options=ModelOptions(model="demo-model"),
    )

    result = await provider.invoke(context)

    assert result == expected
    assert provider.calls[0].options == ModelOptions(model="demo-model")


@pytest.mark.asyncio
async def test_mock_model_provider_stream_yields_response_once():
    expected = Message(
        role="assistant",
        content=[
            TextContent(type="text", text="streamed"),
        ],
    )
    provider = MockModelProvider(responses=[expected])

    context = ModelContext(prompt="", messages=[])

    results = []
    async for message in provider.stream(context):
        results.append(message)

    assert results == [expected]


@pytest.mark.asyncio
async def test_mock_model_provider_stream_uses_configured_snapshots_for_one_turn():
    partial = Message(
        role="assistant",
        content=[
            TextContent(type="text", text="hel"),
        ],
    )
    final = Message(
        role="assistant",
        content=[
            TextContent(type="text", text="hello"),
        ],
    )
    provider = MockModelProvider(stream_responses=[[partial, final]])

    context = ModelContext(prompt="stream prompt", messages=[])

    results = []
    async for message in provider.stream(context):
        results.append(message)

    assert results == [partial, final]
    assert provider.calls[0].prompt == "stream prompt"
