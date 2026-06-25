from dataclasses import dataclass
from typing import Any, Protocol, TypeAlias, runtime_checkable

from foundation.tool_result import StructuredToolResult

ToolInput: TypeAlias = dict[str, Any]
ToolParameters: TypeAlias = dict[str, Any]
ToolResultValue: TypeAlias = (
    StructuredToolResult | str | dict[str, Any] | list[Any] | int | float | bool | None
)


@runtime_checkable
class Tool(Protocol):
    name: str
    description: str
    input_schema: ToolParameters

    async def invoke(self, tool_input: ToolInput) -> ToolResultValue:
        ...


@dataclass(frozen=True)
class ToolDefinition:
    name: str
    description: str
    parameters: ToolParameters


class ToolNotFoundError(ValueError):
    pass


class ToolInputValidationError(ValueError):
    pass


class ToolRegistry:
    def __init__(self, tools: list[Tool] | None = None):
        self._tools: dict[str, Tool] = {}

        for tool in tools or []:
            self.register(tool)

    def register(self, tool: Tool) -> None:
        if tool.name in self._tools:
            raise ValueError(f"Duplicate tool registered: {tool.name}")
        self._tools[tool.name] = tool

    def get(self, name: str) -> Tool:
        if name not in self._tools:
            raise ToolNotFoundError(f"Tool not found: {name}")
        return self._tools[name]

    def all(self) -> list[Tool]:
        return list(self._tools.values())

    def definitions(self) -> list[ToolDefinition]:
        return [get_tool_definition(tool) for tool in self.all()]

    async def invoke(self, name: str, tool_input: ToolInput) -> ToolResultValue:
        tool = self.get(name)
        validate_tool_input(get_tool_parameters(tool), tool_input)
        return await tool.invoke(tool_input)


def get_tool_parameters(tool: Tool) -> ToolParameters:
    parameters = getattr(tool, "parameters", None)
    if isinstance(parameters, dict):
        return parameters

    input_schema = getattr(tool, "input_schema", None)
    if isinstance(input_schema, dict):
        return input_schema

    raise ValueError(f"Tool {tool.name} does not define parameters")



def get_tool_definition(tool: Tool) -> ToolDefinition:
    return ToolDefinition(
        name=tool.name,
        description=tool.description,
        parameters=get_tool_parameters(tool),
    )



def validate_tool_input(parameters: ToolParameters, tool_input: ToolInput) -> ToolInput:
    _validate_against_schema(tool_input, parameters, path="input")
    return tool_input



def _validate_against_schema(value: Any, schema: ToolParameters, path: str) -> None:
    schema_type = schema.get("type")

    if schema_type == "object":
        if not isinstance(value, dict):
            raise ToolInputValidationError(f"{path} must be an object")

        required = schema.get("required", [])
        for field in required:
            if field not in value:
                raise ToolInputValidationError(f"Missing required field: {path}.{field}")

        properties = schema.get("properties", {})
        for key, item in value.items():
            child_schema = properties.get(key)
            if isinstance(child_schema, dict):
                _validate_against_schema(item, child_schema, path=f"{path}.{key}")
        return

    if schema_type == "array":
        if not isinstance(value, list):
            raise ToolInputValidationError(f"{path} must be an array")

        item_schema = schema.get("items")
        if isinstance(item_schema, dict):
            for index, item in enumerate(value):
                _validate_against_schema(item, item_schema, path=f"{path}[{index}]")
        return

    if schema_type == "string":
        if not isinstance(value, str):
            raise ToolInputValidationError(f"{path} must be a string")
        return

    if schema_type == "boolean":
        if not isinstance(value, bool):
            raise ToolInputValidationError(f"{path} must be a boolean")
        return

    if schema_type == "integer":
        if not isinstance(value, int) or isinstance(value, bool):
            raise ToolInputValidationError(f"{path} must be an integer")
        return

    if schema_type == "number":
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            raise ToolInputValidationError(f"{path} must be a number")
        return

    if schema_type is None:
        return

    raise ToolInputValidationError(f"Unsupported schema type {schema_type!r} at {path}")
