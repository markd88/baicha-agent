from dataclasses import dataclass

from agent.skills.skills_middleware import create_skills_middleware
from agent.todos.todos import create_todo_system


@dataclass(frozen=True)
class SharedAgentCapabilities:
    tools: list[object]
    middlewares: list[object]


def create_shared_agent_capabilities(skills_dirs: list[str]) -> SharedAgentCapabilities:
    todo_system = create_todo_system()
    return SharedAgentCapabilities(
        tools=[todo_system.tool],
        middlewares=[create_skills_middleware(skills_dirs), todo_system.middleware],
    )
