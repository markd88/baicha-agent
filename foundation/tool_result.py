from typing import Any, Literal, NotRequired, TypedDict, TypeGuard


class ToolSuccessResult(TypedDict):
    ok: Literal[True]
    summary: str
    data: NotRequired[Any]


class ToolErrorResult(TypedDict):
    ok: Literal[False]
    summary: str
    error: str
    code: NotRequired[str]
    details: NotRequired[dict[str, Any]]


StructuredToolResult = ToolSuccessResult | ToolErrorResult


def ok_tool_result(summary: str, data: Any | None = None) -> ToolSuccessResult:
    result: ToolSuccessResult = {
        "ok": True,
        "summary": summary,
    }
    if data is not None:
        result["data"] = data
    return result


def error_tool_result(
    error: str,
    code: str | None = None,
    details: dict[str, Any] | None = None,
    summary: str | None = None,
) -> ToolErrorResult:
    result: ToolErrorResult = {
        "ok": False,
        "summary": summary or error,
        "error": error,
    }
    if code is not None:
        result["code"] = code
    if details is not None:
        result["details"] = details
    return result


def is_tool_success_result(value: Any) -> TypeGuard[ToolSuccessResult]:
    return (
        isinstance(value, dict)
        and value.get("ok") is True
        and isinstance(value.get("summary"), str)
    )


def is_tool_error_result(value: Any) -> TypeGuard[ToolErrorResult]:
    return (
        isinstance(value, dict)
        and value.get("ok") is False
        and isinstance(value.get("summary"), str)
        and isinstance(value.get("error"), str)
    )


def is_structured_tool_result(value: Any) -> TypeGuard[StructuredToolResult]:
    return is_tool_success_result(value) or is_tool_error_result(value)
