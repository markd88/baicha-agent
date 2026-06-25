from dataclasses import dataclass
from typing import Literal, TypeAlias

TodoStatus: TypeAlias = Literal["pending", "in_progress", "completed", "cancelled"]


@dataclass(frozen=True)
class TodoItem:
    id: str
    content: str
    status: TodoStatus
