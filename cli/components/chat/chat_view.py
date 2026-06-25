from textual.app import ComposeResult
from textual.containers import Vertical

from .chat_input import ChatInput
from .loading_indicator import LoadingIndicator
from .message_list import MessageList


class ChatView(Vertical):
    def compose(self) -> ComposeResult:
        yield MessageList(id="message-list")
        yield LoadingIndicator(id="loading-indicator")
        yield ChatInput(id="chat-input", placeholder="Type a message and press Enter...")

    def add_message(self, *, role: str, text: str) -> None:
        self.query_one(MessageList).add_message(role=role, text=text)

    def focus_input(self) -> None:
        self.query_one(ChatInput).focus()
