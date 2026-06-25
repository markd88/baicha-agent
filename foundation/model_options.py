from dataclasses import dataclass
from typing import Any


@dataclass
class ThinkingOptions:
    enabled: bool = True
    budget_tokens: int | None = None


@dataclass
class ModelOptions:
    model: str | None = None
    max_tokens: int | None = None
    temperature: float | None = None
    thinking: ThinkingOptions | None = None


def to_provider_options(options: ModelOptions | None) -> dict[str, Any] | None:
    if options is None:
        return None

    result: dict[str, Any] = {}

    if options.model is not None:
        result["model"] = options.model
    if options.max_tokens is not None:
        result["max_tokens"] = options.max_tokens
    if options.temperature is not None:
        result["temperature"] = options.temperature
    if options.thinking is not None:
        thinking: dict[str, Any] = {"enabled": options.thinking.enabled}
        if options.thinking.budget_tokens is not None:
            thinking["budget_tokens"] = options.thinking.budget_tokens
        result["thinking"] = thinking

    return result
