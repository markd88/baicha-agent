import asyncio
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Protocol

from agent.skills.types import SkillDefinition
from foundation.messages import Message, ToolUseContent
from foundation.model_options import ModelOptions
from foundation.model_provider import ModelContext
from foundation.tools import Tool

if TYPE_CHECKING:
    from agent.agent import Agent
    from agent.context import ConversationContext


_UNSET = object()
UNSET = _UNSET


@dataclass
class AgentRunContext:
    agent: "Agent"
    user_message: Message
    base_prompt: str
    history: list[Message]
    tools: list[Tool]
    cancel_event: asyncio.Event | None
    available_skills: list[SkillDefinition] = field(default_factory=list)
    requested_skill_name: str | None = None
    conversation: "ConversationContext | None" = None


@dataclass(frozen=True)
class AgentRunContextPatch:
    base_prompt: str | object = _UNSET
    history: list[Message] | object = _UNSET
    tools: list[Tool] | object = _UNSET
    available_skills: list[SkillDefinition] | object = _UNSET
    requested_skill_name: str | None | object = _UNSET


@dataclass
class AgentRunHookContext:
    run_context: AgentRunContext


@dataclass
class AgentStepHookContext:
    run_context: AgentRunContext
    step_index: int


@dataclass(frozen=True)
class ModelContextPatch:
    prompt: str | object = _UNSET
    messages: list[Message] | object = _UNSET
    tools: list[Tool] | object = _UNSET
    options: ModelOptions | None | object = _UNSET
    cancel_event: asyncio.Event | None | object = _UNSET


@dataclass
class ModelHookContext:
    run_context: AgentRunContext
    model_context: ModelContext
    step_index: int


@dataclass(frozen=True)
class AfterModelPatch:
    message: Message | object = _UNSET


@dataclass
class AfterModelHookContext:
    run_context: AgentRunContext
    message: Message
    step_index: int


@dataclass
class ToolUseHookContext:
    run_context: AgentRunContext
    tool_use: ToolUseContent
    step_index: int


@dataclass(frozen=True)
class BeforeToolUseResult:
    base_prompt: str | object = _UNSET
    history: list[Message] | object = _UNSET
    tools: list[Tool] | object = _UNSET
    tool_use: ToolUseContent | object = _UNSET
    skip: bool = False
    result_message: Message | object = _UNSET


@dataclass
class AfterToolUseHookContext:
    run_context: AgentRunContext
    tool_use: ToolUseContent
    result_message: Message
    step_index: int


@dataclass(frozen=True)
class AfterToolUsePatch:
    base_prompt: str | object = _UNSET
    history: list[Message] | object = _UNSET
    tools: list[Tool] | object = _UNSET
    result_message: Message | object = _UNSET


class AgentMiddleware(Protocol):
    async def before_agent_run(self, context: AgentRunHookContext) -> AgentRunContextPatch | None:
        ...

    async def after_agent_run(self, context: AgentRunHookContext) -> AgentRunContextPatch | None:
        ...

    async def before_agent_step(self, context: AgentStepHookContext) -> AgentRunContextPatch | None:
        ...

    async def after_agent_step(self, context: AgentStepHookContext) -> AgentRunContextPatch | None:
        ...

    async def before_model(self, context: ModelHookContext) -> ModelContextPatch | None:
        ...

    async def after_model(self, context: AfterModelHookContext) -> AfterModelPatch | None:
        ...

    async def before_tool_use(self, context: ToolUseHookContext) -> BeforeToolUseResult | None:
        ...

    async def after_tool_use(self, context: AfterToolUseHookContext) -> AfterToolUsePatch | None:
        ...


def is_set(value: object) -> bool:
    return value is not _UNSET


def apply_run_context_patch(run_context: AgentRunContext, patch: AgentRunContextPatch | BeforeToolUseResult | AfterToolUsePatch | None) -> None:
    if patch is None:
        return

    base_prompt = getattr(patch, "base_prompt", _UNSET)
    if is_set(base_prompt):
        run_context.base_prompt = base_prompt
        run_context.agent.prompt = base_prompt

    history = getattr(patch, "history", _UNSET)
    if is_set(history):
        run_context.history = history
        run_context.agent.messages = history

    if is_set(patch.tools):
        run_context.tools = patch.tools
        run_context.agent.tools = patch.tools

    available_skills = getattr(patch, "available_skills", _UNSET)
    if is_set(available_skills):
        run_context.available_skills = available_skills

    requested_skill_name = getattr(patch, "requested_skill_name", _UNSET)
    if is_set(requested_skill_name):
        run_context.requested_skill_name = requested_skill_name
        run_context.agent.requested_skill_name = requested_skill_name


def apply_model_context_patch(model_context: ModelContext, patch: ModelContextPatch | None) -> None:
    if patch is None:
        return

    prompt = getattr(patch, "prompt", _UNSET)
    if is_set(prompt):
        model_context.prompt = prompt
    messages = getattr(patch, "messages", _UNSET)
    if is_set(messages):
        model_context.messages = messages
    if is_set(patch.tools):
        model_context.tools = patch.tools
    if is_set(patch.options):
        model_context.options = patch.options
    if is_set(patch.cancel_event):
        model_context.cancel_event = patch.cancel_event


def apply_after_model_patch(message: Message, patch: AfterModelPatch | None) -> Message:
    if patch is None or not is_set(patch.message):
        return message
    return patch.message


def apply_after_tool_use_patch(
    run_context: AgentRunContext,
    result_message: Message,
    patch: AfterToolUsePatch | None,
) -> Message:
    if patch is None:
        return result_message

    apply_run_context_patch(run_context, patch)
    if is_set(patch.result_message):
        return patch.result_message
    return result_message
