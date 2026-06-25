from dataclasses import dataclass
from typing import Any

from agent.agent_middleware import ModelContextPatch
from foundation.tool_result import ok_tool_result
from foundation.tools import Tool, ToolInput

from .types import TodoItem, TodoStatus

TODO_WRITE_TOOL_NAME = "todo_write"
_REMINDER_STEPS_SINCE_WRITE = 10
_REMINDER_STEPS_BETWEEN_REMINDERS = 10
_VALID_STATUSES: set[TodoStatus] = {"pending", "in_progress", "completed", "cancelled"}
_TOOL_DESCRIPTION = """Create and manage a structured task list for the current session. This helps track progress, organize complex tasks, and demonstrate thoroughness.

## When to Use

1. Complex multi-step tasks requiring 3 or more distinct steps
2. Non-trivial tasks requiring careful planning or multiple operations
3. User explicitly requests a todo list
4. User provides multiple tasks (numbered or comma-separated)
5. After receiving new instructions — capture requirements as todos (use merge=false to add new ones)
6. After completing tasks — mark complete with merge=true and add follow-ups
7. When starting new tasks — mark as in_progress (ideally only one at a time)

## When NOT to Use

1. Single, straightforward tasks
2. Trivial tasks with no organizational benefit
3. Tasks completable in fewer than 3 trivial steps
4. Purely conversational or informational requests

## Task States

- pending: Not yet started
- in_progress: Currently working on (limit to ONE at a time)
- completed: Finished successfully
- cancelled: No longer needed

## Task Management Rules

- Update status in real-time as you work
- Mark tasks complete IMMEDIATELY after finishing (don't batch completions)
- Only ONE task should be in_progress at any time
- Complete current tasks before starting new ones
- If blocked, keep the task as in_progress and create a new task for the blocker

## Merge Behavior

- merge=true: Merges by id — existing ids are updated, new ids are appended. You can send only the changed items.
- merge=false: Replaces the entire list with the provided todos."""


@dataclass(frozen=True)
class TodoSystem:
    tool: Tool
    middleware: object


class TodoWriteTool:
    name = TODO_WRITE_TOOL_NAME
    description = _TOOL_DESCRIPTION
    input_schema = {
        "type": "object",
        "properties": {
            "todos": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "id": {"type": "string"},
                        "content": {"type": "string"},
                        "status": {"type": "string"},
                    },
                    "required": ["id", "content", "status"],
                },
            },
            "merge": {"type": "boolean"},
        },
        "required": ["todos", "merge"],
    }

    def __init__(self, store: list[TodoItem], on_write: callable):
        self._store = store
        self._on_write = on_write

    async def invoke(self, tool_input: ToolInput) -> dict[str, Any]:
        todos = _parse_todos(tool_input["todos"])
        merge = tool_input["merge"]

        if merge:
            for item in todos:
                index = next((i for i, existing in enumerate(self._store) if existing.id == item.id), None)
                if index is not None:
                    self._store[index] = item
                else:
                    self._store.append(item)
        else:
            self._store[:] = todos

        self._on_write()
        return ok_tool_result(summary=_format_summary(self._store), data={"todos": [_todo_to_dict(todo) for todo in self._store]})


def create_todo_system() -> TodoSystem:
    store: list[TodoItem] = []
    steps_since_last_write = float("inf")
    steps_since_last_reminder = float("inf")

    def reset_write_counter() -> None:
        nonlocal steps_since_last_write
        steps_since_last_write = 0

    tool = TodoWriteTool(store, reset_write_counter)

    class TodoMiddleware:
        async def before_model(self, context) -> ModelContextPatch | None:
            nonlocal steps_since_last_write, steps_since_last_reminder
            steps_since_last_write += 1
            steps_since_last_reminder += 1

            if (
                store
                and steps_since_last_write >= _REMINDER_STEPS_SINCE_WRITE
                and steps_since_last_reminder >= _REMINDER_STEPS_BETWEEN_REMINDERS
            ):
                steps_since_last_reminder = 0
                return ModelContextPatch(prompt=context.model_context.prompt + _format_reminder(store))
            return None

        async def after_tool_use(self, context):
            if context.tool_use.name == TODO_WRITE_TOOL_NAME:
                reset_write_counter()
            return None

    return TodoSystem(tool=tool, middleware=TodoMiddleware())


def _parse_todos(raw_todos: Any) -> list[TodoItem]:
    if not isinstance(raw_todos, list):
        raise ValueError("`todos` must be a list.")

    parsed: list[TodoItem] = []
    for index, raw_todo in enumerate(raw_todos):
        if not isinstance(raw_todo, dict):
            raise ValueError(f"Todo at index {index} must be an object.")

        todo_id = raw_todo.get("id")
        content = raw_todo.get("content")
        status = raw_todo.get("status")

        if not isinstance(todo_id, str) or not todo_id:
            raise ValueError(f"Todo at index {index} must include a non-empty string `id`.")
        if not isinstance(content, str) or not content:
            raise ValueError(f"Todo at index {index} must include a non-empty string `content`.")
        if not isinstance(status, str) or status not in _VALID_STATUSES:
            raise ValueError(
                f"Todo at index {index} must include `status` in {sorted(_VALID_STATUSES)!r}."
            )

        parsed.append(TodoItem(id=todo_id, content=content, status=status))

    return parsed


def _todo_to_dict(todo: TodoItem) -> dict[str, str]:
    return {
        "id": todo.id,
        "content": todo.content,
        "status": todo.status,
    }


def _format_summary(todos: list[TodoItem]) -> str:
    counts: dict[TodoStatus, int] = {
        "pending": 0,
        "in_progress": 0,
        "completed": 0,
        "cancelled": 0,
    }
    for todo in todos:
        counts[todo.status] += 1

    parts: list[str] = []
    if counts["pending"] > 0:
        parts.append(f'{counts["pending"]} pending')
    if counts["in_progress"] > 0:
        parts.append(f'{counts["in_progress"]} in_progress')
    if counts["completed"] > 0:
        parts.append(f'{counts["completed"]} completed')
    if counts["cancelled"] > 0:
        parts.append(f'{counts["cancelled"]} cancelled')
    return f"Todo list updated. {len(todos)} items: {', '.join(parts)}."


def _format_reminder(todos: list[TodoItem]) -> str:
    lines = "\n".join(f"{index + 1}. [{todo.status}] {todo.content}" for index, todo in enumerate(todos))
    return (
        "\n<todo_reminder>\n"
        "The todo_write tool hasn't been used recently. If you're working on tasks that benefit from tracking, consider updating your todo list. Only use it if relevant to the current work. Here are the current items:\n\n"
        f"{lines}\n"
        "</todo_reminder>"
    )
