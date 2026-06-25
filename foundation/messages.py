from dataclasses import dataclass
from typing import Any, Literal, TypeAlias

Role = Literal["system", "user", "assistant", "tool"]


@dataclass
class TokenUsage:
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int


@dataclass
class TextContent:
    type: Literal["text"]
    text: str


@dataclass
class ThinkingContent:
    type: Literal["thinking"]
    thinking: str
    signature: str | None = None


@dataclass
class ToolUseContent:
    type: Literal["tool_use"]
    id: str
    name: str
    input: dict[str, Any]


@dataclass
class ToolResultContent:
    type: Literal["tool_result"]
    tool_use_id: str
    content: str


ContentBlock: TypeAlias = TextContent | ThinkingContent | ToolUseContent | ToolResultContent


@dataclass
class Message:
    role: Role
    content: list[ContentBlock]
    usage: TokenUsage | None = None
    streaming: bool = False


def token_usage_to_dict(usage: TokenUsage) -> dict[str, int]:
    return {
        "prompt_tokens": usage.prompt_tokens,
        "completion_tokens": usage.completion_tokens,
        "total_tokens": usage.total_tokens,
    }


def token_usage_from_dict(value: dict[str, Any]) -> TokenUsage:
    prompt_tokens = value.get("prompt_tokens")
    completion_tokens = value.get("completion_tokens")
    total_tokens = value.get("total_tokens")

    if not isinstance(prompt_tokens, int) or isinstance(prompt_tokens, bool):
        raise ValueError("usage.prompt_tokens must be an integer")
    if not isinstance(completion_tokens, int) or isinstance(completion_tokens, bool):
        raise ValueError("usage.completion_tokens must be an integer")
    if not isinstance(total_tokens, int) or isinstance(total_tokens, bool):
        raise ValueError("usage.total_tokens must be an integer")

    return TokenUsage(
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        total_tokens=total_tokens,
    )


def content_block_to_dict(content: ContentBlock) -> dict[str, Any]:
    if isinstance(content, TextContent):
        return {
            "type": "text",
            "text": content.text,
        }

    if isinstance(content, ThinkingContent):
        result: dict[str, Any] = {
            "type": "thinking",
            "thinking": content.thinking,
        }
        if content.signature is not None:
            result["signature"] = content.signature
        return result

    if isinstance(content, ToolUseContent):
        return {
            "type": "tool_use",
            "id": content.id,
            "name": content.name,
            "input": content.input,
        }

    if isinstance(content, ToolResultContent):
        return {
            "type": "tool_result",
            "tool_use_id": content.tool_use_id,
            "content": content.content,
        }

    raise TypeError(f"Unsupported content block: {type(content).__name__}")


def content_block_from_dict(value: dict[str, Any]) -> ContentBlock:
    content_type = value.get("type")

    if content_type == "text":
        text = value.get("text")
        if not isinstance(text, str):
            raise ValueError("text content requires string `text`")
        return TextContent(type="text", text=text)

    if content_type == "thinking":
        thinking = value.get("thinking")
        signature = value.get("signature")
        if not isinstance(thinking, str):
            raise ValueError("thinking content requires string `thinking`")
        if signature is not None and not isinstance(signature, str):
            raise ValueError("thinking content `signature` must be a string when present")
        return ThinkingContent(type="thinking", thinking=thinking, signature=signature)

    if content_type == "tool_use":
        tool_use_id = value.get("id")
        name = value.get("name")
        tool_input = value.get("input")
        if not isinstance(tool_use_id, str):
            raise ValueError("tool_use content requires string `id`")
        if not isinstance(name, str):
            raise ValueError("tool_use content requires string `name`")
        if not isinstance(tool_input, dict):
            raise ValueError("tool_use content requires object `input`")
        return ToolUseContent(type="tool_use", id=tool_use_id, name=name, input=tool_input)

    if content_type == "tool_result":
        tool_use_id = value.get("tool_use_id")
        content = value.get("content")
        if not isinstance(tool_use_id, str):
            raise ValueError("tool_result content requires string `tool_use_id`")
        if not isinstance(content, str):
            raise ValueError("tool_result content requires string `content`")
        return ToolResultContent(type="tool_result", tool_use_id=tool_use_id, content=content)

    raise ValueError(f"Unsupported content type: {content_type!r}")


def message_to_dict(message: Message) -> dict[str, Any]:
    result: dict[str, Any] = {
        "role": message.role,
        "content": [content_block_to_dict(content) for content in message.content],
    }
    if message.usage is not None:
        result["usage"] = token_usage_to_dict(message.usage)
    if message.streaming:
        result["streaming"] = True
    return result


def message_from_dict(value: dict[str, Any]) -> Message:
    role = value.get("role")
    content = value.get("content")
    usage = value.get("usage")
    streaming = value.get("streaming", False)

    if role not in {"system", "user", "assistant", "tool"}:
        raise ValueError(f"Unsupported message role: {role!r}")
    if not isinstance(content, list):
        raise ValueError("message content must be a list")
    if usage is not None and not isinstance(usage, dict):
        raise ValueError("message usage must be an object when present")
    if not isinstance(streaming, bool):
        raise ValueError("message streaming must be a boolean")

    return Message(
        role=role,
        content=[content_block_from_dict(item) for item in content],
        usage=token_usage_from_dict(usage) if usage is not None else None,
        streaming=streaming,
    )


def messages_to_dicts(messages: list[Message]) -> list[dict[str, Any]]:
    return [message_to_dict(message) for message in messages]


def messages_from_dicts(values: list[dict[str, Any]]) -> list[Message]:
    return [message_from_dict(value) for value in values]
