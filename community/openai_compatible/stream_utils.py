import json
from dataclasses import dataclass, field

from foundation.messages import Message, TextContent, ThinkingContent, TokenUsage, ToolUseContent


@dataclass
class ToolCallState:
    id: str = ""
    name: str = ""
    arguments: str = ""


@dataclass
class StreamAccumulator:
    text_content: str = ""
    reasoning_content: str = ""
    tool_calls: dict[int, ToolCallState] = field(default_factory=dict)
    usage: TokenUsage | None = None

    def push(self, chunk: dict) -> None:
        usage = chunk.get("usage")
        if isinstance(usage, dict):
            self.usage = _parse_usage(usage)

        choices = chunk.get("choices") or []
        if not choices:
            return

        delta = choices[0].get("delta") or {}

        text = delta.get("content")
        if isinstance(text, str):
            self.text_content += text

        reasoning = delta.get("reasoning_content")
        if isinstance(reasoning, str):
            self.reasoning_content += reasoning

        for tool_call in delta.get("tool_calls") or []:
            index = tool_call.get("index", 0)
            state = self.tool_calls.setdefault(index, ToolCallState())
            if tool_call.get("id"):
                state.id = tool_call["id"]
            function = tool_call.get("function") or {}
            if function.get("name"):
                state.name = function["name"]
            if function.get("arguments"):
                state.arguments += function["arguments"]

    def snapshot(self, final: bool = False) -> Message:
        content: list[TextContent | ThinkingContent | ToolUseContent] = []

        if self.reasoning_content:
            content.append(ThinkingContent(type="thinking", thinking=self.reasoning_content))

        if self.text_content:
            content.append(TextContent(type="text", text=self.text_content))

        for index in sorted(self.tool_calls):
            tool_call = self.tool_calls[index]
            try:
                input_data = json.loads(tool_call.arguments)
            except json.JSONDecodeError:
                if not final:
                    continue
                input_data = {}

            content.append(
                ToolUseContent(
                    type="tool_use",
                    id=tool_call.id,
                    name=tool_call.name,
                    input=input_data,
                )
            )

        return Message(
            role="assistant",
            content=content,
            usage=self.usage if final else None,
            streaming=not final,
        )


def _parse_usage(usage: dict) -> TokenUsage | None:
    prompt_tokens = usage.get("prompt_tokens")
    completion_tokens = usage.get("completion_tokens")
    total_tokens = usage.get("total_tokens")
    if not isinstance(prompt_tokens, int) or isinstance(prompt_tokens, bool):
        return None
    if not isinstance(completion_tokens, int) or isinstance(completion_tokens, bool):
        return None
    if not isinstance(total_tokens, int) or isinstance(total_tokens, bool):
        return None

    return TokenUsage(
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        total_tokens=total_tokens,
    )
