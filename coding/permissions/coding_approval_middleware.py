from collections.abc import Awaitable, Callable

from agent.agent_middleware import BeforeToolUseResult
from agent.approvals.approval_persistence import ApprovalPersistence
from agent.approvals.approval_types import ApprovalDecision
from foundation.messages import Message, ToolResultContent, ToolUseContent

from .requires_approval import CODING_TOOLS_REQUIRING_APPROVAL

AskApprovalCallback = Callable[[ToolUseContent], Awaitable[ApprovalDecision]]


async def _empty_allow_list(_: str) -> set[str]:
    return set()


def _denied_result_message(tool_use: ToolUseContent) -> Message:
    return Message(
        role="tool",
        content=[
            ToolResultContent(
                type="tool_result",
                tool_use_id=tool_use.id,
                content=(
                    f"User denied execution of tool: {tool_use.name}. "
                    "You must either find an alternative approach or ask the user for clarification."
                ),
            )
        ],
    )


def create_coding_approval_middleware(
    *,
    cwd: str,
    ask_user: AskApprovalCallback,
    requires_approval: set[str] | None = None,
    approval_persistence: ApprovalPersistence | None = None,
) -> object:
    protected_tools = requires_approval or CODING_TOOLS_REQUIRING_APPROVAL
    load_allow_list = _empty_allow_list if approval_persistence is None else approval_persistence.load_allow_list
    persist_allowed_tool = None if approval_persistence is None else approval_persistence.persist_allowed_tool

    class CodingApprovalMiddleware:
        async def before_tool_use(self, context) -> BeforeToolUseResult | None:
            tool_use = context.tool_use
            if tool_use.name not in protected_tools:
                return None

            allowed = await load_allow_list(cwd)
            if tool_use.name in allowed:
                return None

            decision = await ask_user(tool_use)
            if decision == "deny":
                return BeforeToolUseResult(
                    skip=True,
                    result_message=_denied_result_message(tool_use),
                )
            if decision == "allow_always_project" and persist_allowed_tool is not None:
                await persist_allowed_tool(cwd, tool_use.name)
            return None

    return CodingApprovalMiddleware()
