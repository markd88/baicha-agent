from pathlib import Path

from agent.assembly import resolve_runtime_context
from agent.interaction.commands import load_available_commands
from foundation.model import Model

from cli.app import run_textual_app

from .agents import create_baicha_code_agent


def run_baicha_code_interactive(*, model: Model, cwd: Path | None = None) -> int:
    runtime_context = resolve_runtime_context(cwd=cwd)
    commands = load_available_commands(runtime_context.skills_dirs)
    run_textual_app(
        commands=commands,
        cwd=str(runtime_context.cwd),
        agent_factory=lambda app: create_baicha_code_agent(
            model=model,
            cwd=str(runtime_context.cwd),
            skills_dirs=runtime_context.skills_dirs,
            ask_user_question=app.ask_user_question,
            ask_tool_approval=app.ask_tool_approval,
        ),
    )
    return 0
