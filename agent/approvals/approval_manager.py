import asyncio
from collections.abc import Callable
from dataclasses import dataclass

from foundation.messages import ToolUseContent

from .approval_types import ApprovalDecision


@dataclass
class ApprovalRequest:
    tool_use: ToolUseContent
    resolve: Callable[[ApprovalDecision], None]


class ApprovalManager:
    def __init__(self, max_queue_size: int = 20):
        self._max_queue_size = max_queue_size
        self._queue: list[ApprovalRequest] = []
        self._current_request: ApprovalRequest | None = None
        self._subscriber: Callable[[ApprovalRequest | None], None] | None = None

    async def ask_user(self, tool_use: ToolUseContent) -> ApprovalDecision:
        loop = asyncio.get_running_loop()
        future: asyncio.Future[ApprovalDecision] = loop.create_future()

        if len(self._queue) >= self._max_queue_size:
            future.set_result("deny")
            return await future

        self._queue.append(ApprovalRequest(tool_use=tool_use, resolve=future.set_result))
        self._process_queue()
        return await future

    def respond(self, decision: ApprovalDecision) -> None:
        if self._current_request is None:
            return
        self._current_request.resolve(decision)
        self._current_request = None
        self._process_queue()

    def subscribe(
        self,
        callback: Callable[[ApprovalRequest | None], None],
    ) -> Callable[[], None]:
        self._subscriber = callback
        self._process_queue()

        def unsubscribe() -> None:
            self._subscriber = None

        return unsubscribe

    def _process_queue(self) -> None:
        if self._current_request is not None:
            return
        if not self._queue:
            if self._subscriber is not None:
                self._subscriber(None)
            return

        self._current_request = self._queue.pop(0)
        if self._subscriber is not None:
            self._subscriber(self._current_request)
