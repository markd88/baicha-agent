import json
from dataclasses import dataclass
from typing import Any

from foundation.tool_result import (
    StructuredToolResult,
    error_tool_result,
    is_structured_tool_result,
    ok_tool_result,
)


@dataclass(frozen=True)
class ToolResultPolicy:
    include_data: bool = True
    max_string_length: int = 12000


DEFAULT_POLICY = ToolResultPolicy()
TOOL_RESULT_POLICIES: dict[str, ToolResultPolicy] = {
    "file_info": ToolResultPolicy(include_data=False),
    "mkdir": ToolResultPolicy(include_data=False),
    "move_path": ToolResultPolicy(include_data=False),
}


def normalize_tool_result(result: Any) -> StructuredToolResult:
    if is_structured_tool_result(result):
        return result

    if isinstance(result, str):
        if result.startswith("Error:"):
            return error_tool_result(
                error=result.removeprefix("Error:").strip() or result,
                code="EXECUTION_FAILED",
                summary=result,
            )
        return ok_tool_result(summary=_summarize_text(result), data=result)

    return ok_tool_result(summary=_summarize_text(_safe_json_dumps(result)), data=result)


def format_tool_result_for_message(tool_name: str, result: Any) -> str:
    if isinstance(result, str):
        return result

    normalized = normalize_tool_result(result)
    policy = TOOL_RESULT_POLICIES.get(tool_name, DEFAULT_POLICY)

    if normalized["ok"]:
        formatted: dict[str, Any] = {
            "ok": True,
            "summary": normalized["summary"],
        }
        if policy.include_data and "data" in normalized:
            formatted["data"] = _truncate_value(normalized["data"], policy.max_string_length)
        return _safe_json_dumps(formatted)

    formatted = {
        "ok": False,
        "summary": normalized["summary"],
        "error": normalized["error"],
    }
    if "code" in normalized:
        formatted["code"] = normalized["code"]
    if "details" in normalized:
        formatted["details"] = _truncate_value(normalized["details"], policy.max_string_length)
    return _safe_json_dumps(formatted)


def _summarize_text(text: str) -> str:
    return text.splitlines()[0] if text else ""


def _safe_json_dumps(value: Any) -> str:
    return json.dumps(value, default=_json_default)


def _json_default(value: Any) -> Any:
    return repr(value)


def _truncate_value(value: Any, max_string_length: int) -> Any:
    if isinstance(value, str) and len(value) > max_string_length:
        truncated_chars = len(value) - max_string_length
        return f"{value[:max_string_length]}\n... [truncated {truncated_chars} chars]"
    return value
