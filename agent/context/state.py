from collections.abc import Callable
from dataclasses import dataclass, field, replace
from typing import Literal

from foundation.messages import Message

ConversationEntryKind = Literal["conversation", "tool"]
TrimDynamicEntries = Callable[[list["ConversationEntry"], int | None], list["ConversationEntry"]]


@dataclass(frozen=True)
class ConversationEntry:
    kind: ConversationEntryKind
    message: Message


@dataclass(frozen=True)
class ConversationContext:
    prompt: str
    pinned_messages: list[Message]
    dynamic_entries: list[ConversationEntry] = field(default_factory=list)
    max_dynamic_messages: int | None = None
    trim_dynamic_entries: TrimDynamicEntries | None = None


def build_conversation_context(
    *,
    prompt: str,
    pinned_messages: list[Message] | None = None,
    messages: list[Message] | None = None,
    max_dynamic_messages: int | None = None,
    trim_dynamic_entries: TrimDynamicEntries | None = None,
) -> ConversationContext:
    return ConversationContext(
        prompt=prompt,
        pinned_messages=list(pinned_messages or []),
        dynamic_entries=[ConversationEntry(kind=_entry_kind(message), message=message) for message in (messages or [])],
        max_dynamic_messages=max_dynamic_messages,
        trim_dynamic_entries=trim_dynamic_entries,
    )


def append_dynamic_message(conversation: ConversationContext, message: Message) -> ConversationContext:
    return replace(
        conversation,
        dynamic_entries=[*conversation.dynamic_entries, ConversationEntry(kind=_entry_kind(message), message=message)],
    )


def replace_dynamic_messages(conversation: ConversationContext, messages: list[Message]) -> ConversationContext:
    return replace(
        conversation,
        dynamic_entries=[ConversationEntry(kind=_entry_kind(message), message=message) for message in messages],
    )


def assemble_conversation_messages(conversation: ConversationContext) -> list[Message]:
    trim_dynamic_entries = conversation.trim_dynamic_entries or _trim_entries
    entries = trim_dynamic_entries(conversation.dynamic_entries, conversation.max_dynamic_messages)
    return [*conversation.pinned_messages, *(entry.message for entry in entries)]


def derive_message_history(conversation: ConversationContext) -> list[Message]:
    return [*conversation.pinned_messages, *(entry.message for entry in conversation.dynamic_entries)]


def _trim_entries(entries: list[ConversationEntry], max_dynamic_messages: int | None) -> list[ConversationEntry]:
    if max_dynamic_messages is None or max_dynamic_messages < 0:
        return entries
    if max_dynamic_messages == 0:
        return []
    if len(entries) <= max_dynamic_messages:
        return entries
    return entries[-max_dynamic_messages:]


def _entry_kind(message: Message) -> ConversationEntryKind:
    if message.role == "tool":
        return "tool"
    return "conversation"
