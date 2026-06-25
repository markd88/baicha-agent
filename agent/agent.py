import asyncio
from collections.abc import AsyncGenerator
from dataclasses import dataclass, field

from agent.agent_events import AgentEvent, AgentMessageEvent, AgentProgressEvent, AgentToolEvent
from agent.agent_middleware import (
    AfterModelHookContext,
    AfterToolUseHookContext,
    AgentMiddleware,
    AgentRunContext,
    AgentRunHookContext,
    AgentStepHookContext,
    BeforeToolUseResult,
    ModelHookContext,
    ToolUseHookContext,
    UNSET,
    apply_after_model_patch,
    apply_model_context_patch,
    apply_run_context_patch,
    is_set,
)
from agent.context import (
    ConversationContext,
    append_dynamic_message,
    assemble_conversation_messages,
    build_conversation_context,
    derive_message_history,
)
from agent.tool_result_runtime import format_tool_result_for_message
from foundation.messages import Message, TextContent, ToolUseContent, ToolResultContent
from foundation.model import Model
from foundation.model_provider import ModelContext
from foundation.tool_result import error_tool_result
from foundation.tools import Tool, ToolInputValidationError, ToolNotFoundError, ToolRegistry


@dataclass
class Agent:
    model: Model
    prompt: str
    messages: list[Message] = field(default_factory=list)
    tools: list[Tool] = field(default_factory=list)
    middlewares: list[AgentMiddleware] = field(default_factory=list)
    requested_skill_name: str | None = None
    max_steps: int = 100
    max_context_messages: int | None = None
    _cancel_event: asyncio.Event | None = field(default=None, init=False, repr=False)
    _streaming: bool = field(default=False, init=False, repr=False)
    _conversation: ConversationContext = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self._conversation = build_conversation_context(
            prompt=self.prompt,
            pinned_messages=self.messages,
            max_dynamic_messages=self.max_context_messages,
        )
        self.messages = assemble_conversation_messages(self._conversation)

    async def run(self, text: str) -> Message:
        final_message: Message | None = None

        async for event in self.events(text):
            if isinstance(event, AgentMessageEvent) and event.message.role == "assistant":
                final_message = event.message

        if final_message is None:
            raise RuntimeError("Agent run finished without producing an assistant message")

        return final_message

    def abort(self) -> None:
        if self._cancel_event is not None:
            self._cancel_event.set()

    async def stream(self, text: str) -> AsyncGenerator[Message]:
        async for event in self.events(text):
            if isinstance(event, AgentProgressEvent) and event.phase == "thinking" and event.snapshot is not None:
                yield event.snapshot
            elif isinstance(event, AgentMessageEvent) and event.message.role == "assistant":
                yield event.message

    async def events(self, text: str) -> AsyncGenerator[AgentEvent]:
        if self._streaming:
            raise RuntimeError("Agent is already streaming")

        self._streaming = True
        self._cancel_event = asyncio.Event()

        user_message = Message(
            role="user",
            content=[
                TextContent(type="text", text=text),
            ],
        )
        self._set_conversation(append_dynamic_message(self._conversation, user_message))
        run_context = AgentRunContext(
            agent=self,
            user_message=user_message,
            base_prompt=self._conversation.prompt,
            history=self.messages,
            tools=self.tools,
            cancel_event=self._cancel_event,
            requested_skill_name=self.requested_skill_name,
            conversation=self._conversation,
        )

        try:
            await self._run_before_agent_run(run_context)

            for step_index in range(1, self.max_steps + 1):
                self._raise_if_aborted()
                await self._run_before_agent_step(run_context, step_index)

                conversation = self._conversation
                self._sync_run_context(run_context)
                model_context = ModelContext(
                    prompt=conversation.prompt,
                    messages=assemble_conversation_messages(conversation),
                    tools=run_context.tools,
                    cancel_event=run_context.cancel_event,
                )
                await self._run_before_model(run_context, model_context, step_index)

                assistant_message: Message | None = None
                async for snapshot in self.model.stream(
                    prompt=model_context.prompt,
                    messages=model_context.messages,
                    tools=model_context.tools,
                    options=model_context.options,
                    cancel_event=model_context.cancel_event,
                ):
                    self._raise_if_aborted()
                    assistant_message = snapshot
                    if snapshot.streaming:
                        yield self._build_thinking_progress_event(snapshot)

                if assistant_message is None:
                    raise RuntimeError("Model stream produced no assistant message")

                assistant_message = self._finalize_assistant_message(assistant_message)
                assistant_message = await self._run_after_model(run_context, assistant_message, step_index)
                self._set_conversation(append_dynamic_message(self._conversation, assistant_message))
                self._sync_run_context(run_context)
                yield AgentMessageEvent(type="message", message=assistant_message)

                tool_uses = self._extract_tool_uses(assistant_message)
                if not tool_uses:
                    await self._run_after_agent_step(run_context, step_index)
                    await self._run_after_agent_run(run_context)
                    return

                async for event in self._execute_tool_uses(run_context, tool_uses, step_index):
                    yield event

                await self._run_after_agent_step(run_context, step_index)

            raise RuntimeError(
                f"Maximum number of steps reached before the agent produced a final answer ({self.max_steps})"
            )
        finally:
            self._streaming = False
            self._cancel_event = None

    async def _execute_tool_uses(
        self,
        run_context: AgentRunContext,
        tool_uses: list[ToolUseContent],
        step_index: int,
    ) -> AsyncGenerator[AgentEvent]:
        for tool_use in tool_uses:
            yield AgentProgressEvent(
                type="progress",
                phase="tool",
                tool_name=tool_use.name,
                tool_use_id=tool_use.id,
                status="started",
            )
            yield AgentToolEvent(type="tool", status="started", tool_use=tool_use)

        tasks = [
            asyncio.create_task(self._execute_tool_use_at_index(run_context, index, tool_use, step_index))
            for index, tool_use in enumerate(tool_uses)
        ]

        pending_results: dict[int, tuple[ToolUseContent, Message]] = {}
        next_index = 0

        try:
            for task in asyncio.as_completed(tasks):
                self._raise_if_aborted()
                index, final_tool_use, result_message = await task
                pending_results[index] = (final_tool_use, result_message)

                while next_index in pending_results:
                    completed_tool_use, completed_message = pending_results.pop(next_index)
                    self._set_conversation(append_dynamic_message(self._conversation, completed_message))
                    self._sync_run_context(run_context)
                    yield AgentProgressEvent(
                        type="progress",
                        phase="tool",
                        tool_name=completed_tool_use.name,
                        tool_use_id=completed_tool_use.id,
                        status="completed",
                    )
                    yield AgentToolEvent(
                        type="tool",
                        status="completed",
                        tool_use=completed_tool_use,
                        result_message=completed_message,
                    )
                    yield AgentMessageEvent(type="message", message=completed_message)
                    next_index += 1
        finally:
            for task in tasks:
                if not task.done():
                    task.cancel()

    async def _execute_tool_use_at_index(
        self,
        run_context: AgentRunContext,
        index: int,
        tool_use: ToolUseContent,
        step_index: int,
    ) -> tuple[int, ToolUseContent, Message]:
        before_tool_use_result = await self._run_before_tool_use(run_context, tool_use, step_index)
        if is_set(before_tool_use_result.tool_use):
            tool_use = before_tool_use_result.tool_use

        if before_tool_use_result.skip:
            if not is_set(before_tool_use_result.result_message):
                raise RuntimeError("before_tool_use skip requires a result_message")
            result_message = before_tool_use_result.result_message
            result_message = await self._run_after_tool_use(run_context, tool_use, result_message, step_index)
            return index, tool_use, result_message

        try:
            raw_result = await self._tool_registry(run_context.tools).invoke(tool_use.name, tool_use.input)
        except ToolNotFoundError as error:
            raw_result = error_tool_result(str(error), code="TOOL_NOT_FOUND")
        except ToolInputValidationError as error:
            raw_result = error_tool_result(str(error), code="INVALID_INPUT")
        except Exception as error:
            raw_result = error_tool_result(str(error), code="EXECUTION_FAILED")

        result = format_tool_result_for_message(tool_use.name, raw_result)
        result_message = self._build_tool_message(tool_use_id=tool_use.id, result=result)
        result_message = await self._run_after_tool_use(run_context, tool_use, result_message, step_index)
        return index, tool_use, result_message

    def _build_thinking_progress_event(self, snapshot: Message) -> AgentProgressEvent:
        return AgentProgressEvent(
            type="progress",
            phase="thinking",
            snapshot=snapshot,
        )

    def _finalize_assistant_message(self, message: Message) -> Message:
        if not message.streaming:
            return message

        return Message(
            role=message.role,
            content=message.content,
            usage=message.usage,
            streaming=False,
        )

    async def _run_before_agent_run(self, run_context: AgentRunContext) -> None:
        hook_context = AgentRunHookContext(run_context=run_context)
        for middleware in self.middlewares:
            hook = getattr(middleware, "before_agent_run", None)
            if hook is None:
                continue
            self._apply_run_context_patch(run_context, await hook(hook_context))

    async def _run_after_agent_run(self, run_context: AgentRunContext) -> None:
        hook_context = AgentRunHookContext(run_context=run_context)
        for middleware in self.middlewares:
            hook = getattr(middleware, "after_agent_run", None)
            if hook is None:
                continue
            self._apply_run_context_patch(run_context, await hook(hook_context))

    async def _run_before_agent_step(self, run_context: AgentRunContext, step_index: int) -> None:
        hook_context = AgentStepHookContext(run_context=run_context, step_index=step_index)
        for middleware in self.middlewares:
            hook = getattr(middleware, "before_agent_step", None)
            if hook is None:
                continue
            self._apply_run_context_patch(run_context, await hook(hook_context))

    async def _run_after_agent_step(self, run_context: AgentRunContext, step_index: int) -> None:
        hook_context = AgentStepHookContext(run_context=run_context, step_index=step_index)
        for middleware in self.middlewares:
            hook = getattr(middleware, "after_agent_step", None)
            if hook is None:
                continue
            self._apply_run_context_patch(run_context, await hook(hook_context))

    async def _run_before_model(
        self,
        run_context: AgentRunContext,
        model_context: ModelContext,
        step_index: int,
    ) -> None:
        hook_context = ModelHookContext(
            run_context=run_context,
            model_context=model_context,
            step_index=step_index,
        )
        for middleware in self.middlewares:
            hook = getattr(middleware, "before_model", None)
            if hook is None:
                continue
            apply_model_context_patch(model_context, await hook(hook_context))

    async def _run_after_model(
        self,
        run_context: AgentRunContext,
        message: Message,
        step_index: int,
    ) -> Message:
        hook_context = AfterModelHookContext(
            run_context=run_context,
            message=message,
            step_index=step_index,
        )
        for middleware in self.middlewares:
            hook = getattr(middleware, "after_model", None)
            if hook is None:
                continue
            message = apply_after_model_patch(message, await hook(hook_context))
            hook_context = AfterModelHookContext(
                run_context=run_context,
                message=message,
                step_index=step_index,
            )
        return message

    async def _run_before_tool_use(
        self,
        run_context: AgentRunContext,
        tool_use: ToolUseContent,
        step_index: int,
    ) -> BeforeToolUseResult:
        current_tool_use = tool_use
        aggregated_base_prompt = UNSET
        aggregated_history = UNSET
        aggregated_tools = UNSET

        for middleware in self.middlewares:
            hook = getattr(middleware, "before_tool_use", None)
            if hook is None:
                continue
            hook_context = ToolUseHookContext(
                run_context=run_context,
                tool_use=current_tool_use,
                step_index=step_index,
            )
            hook_result = await hook(hook_context)
            if hook_result is None:
                continue
            self._apply_run_context_patch(run_context, hook_result)
            if is_set(hook_result.base_prompt):
                aggregated_base_prompt = hook_result.base_prompt
            if is_set(hook_result.history):
                aggregated_history = hook_result.history
            if is_set(hook_result.tools):
                aggregated_tools = hook_result.tools
            if is_set(hook_result.tool_use):
                current_tool_use = hook_result.tool_use
            if hook_result.skip:
                return BeforeToolUseResult(
                    base_prompt=aggregated_base_prompt,
                    history=aggregated_history,
                    tools=aggregated_tools,
                    tool_use=current_tool_use,
                    skip=True,
                    result_message=hook_result.result_message,
                )

        return BeforeToolUseResult(
            base_prompt=aggregated_base_prompt,
            history=aggregated_history,
            tools=aggregated_tools,
            tool_use=current_tool_use,
            skip=False,
        )

    async def _run_after_tool_use(
        self,
        run_context: AgentRunContext,
        tool_use: ToolUseContent,
        result_message: Message,
        step_index: int,
    ) -> Message:
        current_result_message = result_message
        for middleware in self.middlewares:
            hook = getattr(middleware, "after_tool_use", None)
            if hook is None:
                continue
            hook_context = AfterToolUseHookContext(
                run_context=run_context,
                tool_use=tool_use,
                result_message=current_result_message,
                step_index=step_index,
            )
            patch = await hook(hook_context)
            self._apply_run_context_patch(run_context, patch)
            if patch is not None and is_set(patch.result_message):
                current_result_message = patch.result_message
        return current_result_message

    def _apply_run_context_patch(self, run_context: AgentRunContext, patch: object) -> None:
        apply_run_context_patch(run_context, patch)
        self._set_conversation(self._bridge_history_to_conversation(run_context.base_prompt, run_context.history))
        self._sync_run_context(run_context)

    def _bridge_history_to_conversation(self, base_prompt: str, history: list[Message]) -> ConversationContext:
        pinned_count = min(len(self._conversation.pinned_messages), len(history))
        return build_conversation_context(
            prompt=base_prompt,
            pinned_messages=history[:pinned_count],
            messages=history[pinned_count:],
            max_dynamic_messages=self.max_context_messages,
            trim_dynamic_entries=self._conversation.trim_dynamic_entries,
        )

    def _set_conversation(self, conversation: ConversationContext) -> None:
        self._conversation = conversation
        self.prompt = conversation.prompt
        self.messages = derive_message_history(conversation)

    def _sync_run_context(self, run_context: AgentRunContext) -> None:
        run_context.base_prompt = self._conversation.prompt
        run_context.history = self.messages
        run_context.conversation = self._conversation

    def _tool_registry(self, tools: list[Tool]) -> ToolRegistry:
        return ToolRegistry(tools)

    def _raise_if_aborted(self) -> None:
        if self._cancel_event is not None and self._cancel_event.is_set():
            raise RuntimeError("Agent run was aborted")

    def _extract_tool_uses(self, message: Message) -> list[ToolUseContent]:
        tool_uses: list[ToolUseContent] = []
        for content in message.content:
            if isinstance(content, ToolUseContent):
                tool_uses.append(content)
        return tool_uses

    def _build_tool_message(self, tool_use_id: str, result: str) -> Message:
        return Message(
            role="tool",
            content=[
                ToolResultContent(
                    type="tool_result",
                    tool_use_id=tool_use_id,
                    content=result,
                )
            ],
        )
