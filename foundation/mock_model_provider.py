from collections.abc import AsyncGenerator
from dataclasses import dataclass, field
import copy

from .messages import Message
from .model_provider import ModelContext, ModelProvider


@dataclass
class MockModelProvider(ModelProvider):
    responses: list[Message] = field(default_factory=list)
    stream_responses: list[list[Message]] = field(default_factory=list)
    calls: list[ModelContext] = field(default_factory=list)

    async def invoke(self, context: ModelContext) -> Message:
        self._record_call(context)
        self._raise_if_cancelled(context)

        if not self.responses:
            raise ValueError("No more mock responses available")

        return self.responses.pop(0)

    async def stream(self, context: ModelContext) -> AsyncGenerator[Message]:
        self._record_call(context)
        self._raise_if_cancelled(context)

        if self.stream_responses:
            snapshots = self.stream_responses.pop(0)
            for message in snapshots:
                self._raise_if_cancelled(context)
                yield message
            return

        if not self.responses:
            raise ValueError("No more mock responses available")

        self._raise_if_cancelled(context)
        yield self.responses.pop(0)

    def _raise_if_cancelled(self, context: ModelContext) -> None:
        if context.cancel_event is not None and context.cancel_event.is_set():
            raise RuntimeError("Model stream aborted")

    def _record_call(self, context: ModelContext) -> None:
        self.calls.append(
            ModelContext(
                prompt=context.prompt,
                messages=copy.deepcopy(context.messages),
                tools=list(context.tools) if context.tools else None,
                options=copy.deepcopy(context.options),
                cancel_event=context.cancel_event,
            )
        )
