from pathlib import Path

from agent.agent import Agent
from agent.assembly import (
    create_shared_agent_capabilities,
    load_agents_preload_messages,
    resolve_runtime_context,
)
from foundation.model import Model

from coding.permissions import (
    ApprovalPersistence,
    AskApprovalCallback,
    FileApprovalPersistence,
    create_coding_approval_middleware,
)
from coding.tools import (
    ApplyPatchTool,
    AskUserQuestionCallback,
    AskUserQuestionTool,
    BashTool,
    FileInfoTool,
    GlobSearchTool,
    GrepSearchTool,
    ListFilesTool,
    MkdirTool,
    MovePathTool,
    ReadFileTool,
    StrReplaceTool,
    WriteFileTool,
)


def create_baicha_code_agent(
    *,
    model: Model,
    cwd: str | None = None,
    skills_dirs: list[str] | None = None,
    ask_user_question: AskUserQuestionCallback | None = None,
    requested_skill_name: str | None = None,
    ask_tool_approval: AskApprovalCallback | None = None,
    approval_persistence: ApprovalPersistence | None = None,
) -> Agent:
    runtime_context = resolve_runtime_context(cwd=cwd, skills_dirs=skills_dirs)
    initial_messages = load_agents_preload_messages(runtime_context.cwd)
    shared_capabilities = create_shared_agent_capabilities(runtime_context.skills_dirs)

    tools = [
        BashTool(),
        FileInfoTool(),
        ListFilesTool(),
        GlobSearchTool(),
        GrepSearchTool(),
        MkdirTool(),
        MovePathTool(),
        ReadFileTool(),
        WriteFileTool(),
        StrReplaceTool(),
        ApplyPatchTool(),
        *shared_capabilities.tools,
    ]
    if ask_user_question is not None:
        tools.append(AskUserQuestionTool(ask_user_question))

    middlewares = [*shared_capabilities.middlewares]
    if ask_tool_approval is not None:
        middlewares.append(
            create_coding_approval_middleware(
                cwd=str(runtime_context.cwd),
                ask_user=ask_tool_approval,
                approval_persistence=approval_persistence or FileApprovalPersistence(),
            )
        )

    return Agent(
        model=model,
        prompt=_build_prompt(runtime_context.cwd),
        messages=initial_messages,
        tools=tools,
        middlewares=middlewares,
        requested_skill_name=requested_skill_name,
    )


def create_coding_agent(**kwargs) -> Agent:
    return create_baicha_code_agent(**kwargs)


def _build_prompt(cwd: Path) -> str:
    return f'''<agent name="Baicha Code" role="coding_agent" description="A coding agent product built on baicha-foundation">
Use the given tools and skills to perform parallel/sequential operations and solve the user's problem in the given working directory.
</agent>

<working_directory dir="{cwd}/" />

<tool_usage>
- Inspect directories before assuming file paths.
- Prefer list_files or glob_search to discover files.
- Prefer grep_search to locate relevant content.
- Read a file before editing it.
- Prefer apply_patch for targeted edits.
- If apply_patch fails, re-read the file and choose a safer edit strategy.
- Do not repeat the same failing tool call with unchanged invalid input.
- Use tool result summaries and error codes to decide the next step.
</tool_usage>

<notes>
- Never try to start a local static server. Let the user do it.
- If the user's input is a simple task or a greeting, you should just respond with a simple answer and then stop.
</notes>
'''
