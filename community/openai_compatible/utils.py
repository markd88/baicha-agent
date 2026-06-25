import json
from typing import Any

from foundation.messages import (
    Message,
    TextContent,
    ThinkingContent,
    ToolResultContent,
    ToolUseContent,
)
from foundation.model_options import ModelOptions, to_provider_options
from foundation.tools import Tool, get_tool_definition


def build_request_payload(
    context_messages: list[Message],
    prompt: str,
    tools: list[Tool] | None,
    options: ModelOptions | None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "messages": convert_to_openai_messages(context_messages, prompt),
        "temperature": 0,
    }

    if tools:
        payload["tools"] = convert_to_openai_tools(tools)

    provider_options = to_provider_options(options)
    if provider_options:
        payload.update(provider_options)

    return payload


def convert_to_openai_messages(messages: list[Message], prompt: str) -> list[dict[str, Any]]:
    openai_messages: list[dict[str, Any]] = []

    if prompt:
        openai_messages.append(
            {
                "role": "system",
                "content": prompt,
            }
        )

    for message in messages:
        if message.role in {"system", "user"}:
            openai_messages.append(
                {
                    "role": message.role,
                    "content": render_text_content(message),
                }
            )
        elif message.role == "assistant":
            assistant_message: dict[str, Any] = {
                "role": "assistant",
                "content": "",
            }
            text_parts: list[str] = []
            tool_calls: list[dict[str, Any]] = []

            for content in message.content:
                if isinstance(content, TextContent):
                    text_parts.append(content.text)
                elif isinstance(content, ThinkingContent):
                    assistant_message["reasoning_content"] = content.thinking
                elif isinstance(content, ToolUseContent):
                    tool_calls.append(
                        {
                            "id": content.id,
                            "type": "function",
                            "function": {
                                "name": content.name,
                                "arguments": json.dumps(content.input),
                            },
                        }
                    )

            assistant_message["content"] = "\n".join(text_parts)
            if tool_calls:
                assistant_message["tool_calls"] = tool_calls

            openai_messages.append(assistant_message)
        elif message.role == "tool":
            for content in message.content:
                if isinstance(content, ToolResultContent):
                    openai_messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": content.tool_use_id,
                            "content": content.content,
                        }
                    )

    return openai_messages


def convert_to_openai_tools(tools: list[Tool]) -> list[dict[str, Any]]:
    return [
        {
            "type": "function",
            "function": {
                "name": definition.name,
                "description": definition.description,
                "parameters": definition.parameters,
            },
        }
        for definition in (get_tool_definition(tool) for tool in tools)
    ]


def parse_assistant_message(message: dict[str, Any], usage: dict[str, Any] | None = None) -> Message:
    content: list[TextContent | ThinkingContent | ToolUseContent] = []

    reasoning = message.get("reasoning_content")
    if isinstance(reasoning, str) and reasoning:
        content.append(ThinkingContent(type="thinking", thinking=reasoning))

    text = message.get("content")
    if isinstance(text, str) and text:
        content.append(TextContent(type="text", text=text))

    tool_calls = message.get("tool_calls") or []
    for tool_call in tool_calls:
        function = tool_call.get("function") or {}
        arguments = function.get("arguments", "{}")
        try:
            input_data = json.loads(arguments)
        except json.JSONDecodeError:
            input_data = {}

        content.append(
            ToolUseContent(
                type="tool_use",
                id=tool_call.get("id", ""),
                name=function.get("name", ""),
                input=input_data,
            )
        )

    return Message(
        role="assistant",
        content=content,
        usage=_parse_usage(usage),
    )


def render_text_content(message: Message) -> str:
    parts: list[str] = []
    for content in message.content:
        if isinstance(content, TextContent):
            parts.append(content.text)
        elif isinstance(content, ThinkingContent):
            parts.append(content.thinking)
        elif isinstance(content, ToolResultContent):
            parts.append(content.content)
    return "\n".join(parts)


def _parse_usage(usage: dict[str, Any] | None) -> Any:
    if usage is None:
        return None

    prompt_tokens = usage.get("prompt_tokens")
    completion_tokens = usage.get("completion_tokens")
    total_tokens = usage.get("total_tokens")
    if not isinstance(prompt_tokens, int) or isinstance(prompt_tokens, bool):
        return None
    if not isinstance(completion_tokens, int) or isinstance(completion_tokens, bool):
        return None
    if not isinstance(total_tokens, int) or isinstance(total_tokens, bool):
        return None

    from foundation.messages import TokenUsage

    return TokenUsage(
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        total_tokens=total_tokens,
    )
