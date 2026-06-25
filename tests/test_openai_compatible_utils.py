from foundation.messages import (
    Message,
    TextContent,
    ThinkingContent,
    TokenUsage,
    ToolResultContent,
    ToolUseContent,
    message_from_dict,
    message_to_dict,
)
from foundation.model_options import ModelOptions, ThinkingOptions

from community.openai_compatible.utils import (
    build_request_payload,
    convert_to_openai_messages,
    convert_to_openai_tools,
    parse_assistant_message,
)
from coding.tools.read_file_tool import ReadFileTool


def test_convert_to_openai_messages_includes_prompt_thinking_and_tool_results():
    messages = [
        Message(role="user", content=[TextContent(type="text", text="hello")]),
        Message(
            role="assistant",
            content=[
                ThinkingContent(type="thinking", thinking="reasoning"),
                TextContent(type="text", text="working"),
                ToolUseContent(type="tool_use", id="call-1", name="read_file", input={"path": "a.txt"}),
            ],
        ),
        Message(
            role="tool",
            content=[ToolResultContent(type="tool_result", tool_use_id="call-1", content="file text")],
        ),
    ]

    converted = convert_to_openai_messages(messages, "system prompt")

    assert converted[0] == {"role": "system", "content": "system prompt"}
    assert converted[1] == {"role": "user", "content": "hello"}
    assert converted[2]["reasoning_content"] == "reasoning"
    assert converted[2]["content"] == "working"
    assert converted[2]["tool_calls"][0]["function"]["name"] == "read_file"
    assert converted[3] == {"role": "tool", "tool_call_id": "call-1", "content": "file text"}


def test_convert_to_openai_tools_uses_tool_input_schema():
    tools = convert_to_openai_tools([ReadFileTool()])

    assert tools[0]["function"]["name"] == "read_file"
    assert tools[0]["function"]["parameters"]["required"] == ["path"]


def test_parse_assistant_message_supports_thinking_text_tool_calls_and_usage():
    message = {
        "reasoning_content": "think first",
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

    parsed = parse_assistant_message(
        message,
        usage={"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
    )

    assert parsed.role == "assistant"
    assert parsed.content[0] == ThinkingContent(type="thinking", thinking="think first")
    assert parsed.content[1] == TextContent(type="text", text="done")
    assert parsed.content[2] == ToolUseContent(
        type="tool_use",
        id="call-1",
        name="read_file",
        input={"path": "a.txt"},
    )
    assert parsed.usage == TokenUsage(prompt_tokens=10, completion_tokens=5, total_tokens=15)


def test_parse_assistant_message_falls_back_to_empty_input_for_invalid_tool_json():
    message = {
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

    parsed = parse_assistant_message(message)

    assert parsed == Message(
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


def test_parse_assistant_message_supports_tool_calls_without_text():
    message = {
        "content": None,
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

    parsed = parse_assistant_message(message)

    assert parsed == Message(
        role="assistant",
        content=[
            ToolUseContent(
                type="tool_use",
                id="call-1",
                name="read_file",
                input={"path": "a.txt"},
            )
        ],
        streaming=False,
    )


def test_build_request_payload_merges_typed_options_last():
    payload = build_request_payload(
        context_messages=[],
        prompt="prompt",
        tools=[ReadFileTool()],
        options=ModelOptions(
            model="gpt-4o-mini",
            temperature=0.2,
            max_tokens=1000,
            thinking=ThinkingOptions(enabled=True, budget_tokens=4000),
        ),
    )

    assert payload["temperature"] == 0.2
    assert payload["model"] == "gpt-4o-mini"
    assert payload["max_tokens"] == 1000
    assert payload["thinking"] == {"enabled": True, "budget_tokens": 4000}
    assert payload["tools"][0]["function"]["name"] == "read_file"


def test_message_dict_helpers_round_trip_thinking_usage_and_streaming():
    message = Message(
        role="assistant",
        content=[
            ThinkingContent(type="thinking", thinking="reasoning", signature="sig-1"),
            TextContent(type="text", text="done"),
        ],
        usage=TokenUsage(prompt_tokens=1, completion_tokens=2, total_tokens=3),
        streaming=True,
    )

    serialized = message_to_dict(message)

    assert serialized == {
        "role": "assistant",
        "content": [
            {"type": "thinking", "thinking": "reasoning", "signature": "sig-1"},
            {"type": "text", "text": "done"},
        ],
        "usage": {"prompt_tokens": 1, "completion_tokens": 2, "total_tokens": 3},
        "streaming": True,
    }
    assert message_from_dict(serialized) == message
