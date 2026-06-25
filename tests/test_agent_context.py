from agent.context import (
    ConversationContext,
    ConversationEntry,
    append_dynamic_message,
    assemble_conversation_messages,
    build_conversation_context,
    replace_dynamic_messages,
)
from foundation.messages import Message, TextContent, ToolResultContent


def text_message(role: str, text: str) -> Message:
    return Message(role=role, content=[TextContent(type="text", text=text)])


def tool_message(tool_use_id: str, content: str) -> Message:
    return Message(
        role="tool",
        content=[
            ToolResultContent(
                type="tool_result",
                tool_use_id=tool_use_id,
                content=content,
            )
        ],
    )


def test_build_conversation_context_separates_pinned_conversation_and_tool_entries() -> None:
    preload = text_message("user", "Repo policy")
    user_message = text_message("user", "hello")
    assistant_message = text_message("assistant", "working")
    tool_result = tool_message("call-1", "ok")

    conversation = build_conversation_context(
        prompt="base prompt",
        pinned_messages=[preload],
        messages=[user_message, assistant_message, tool_result],
    )

    assert conversation == ConversationContext(
        prompt="base prompt",
        pinned_messages=[preload],
        dynamic_entries=[
            ConversationEntry(kind="conversation", message=user_message),
            ConversationEntry(kind="conversation", message=assistant_message),
            ConversationEntry(kind="tool", message=tool_result),
        ],
        max_dynamic_messages=None,
    )


def test_append_dynamic_message_keeps_existing_pinned_prefix() -> None:
    preload = text_message("user", "Repo policy")
    conversation = build_conversation_context(prompt="base prompt", pinned_messages=[preload])

    updated = append_dynamic_message(conversation, text_message("user", "hello"))

    assert updated == ConversationContext(
        prompt="base prompt",
        pinned_messages=[preload],
        dynamic_entries=[
            ConversationEntry(kind="conversation", message=text_message("user", "hello")),
        ],
        max_dynamic_messages=None,
        trim_dynamic_entries=None,
    )



def test_append_dynamic_message_tags_tool_messages_as_tool_entries() -> None:
    conversation = build_conversation_context(prompt="base prompt")
    result_message = tool_message("call-1", "ok")

    updated = append_dynamic_message(conversation, result_message)

    assert updated.dynamic_entries == [ConversationEntry(kind="tool", message=result_message)]



def test_replace_dynamic_messages_rebuilds_dynamic_entries_but_keeps_pinned_messages() -> None:
    preload = text_message("user", "Repo policy")
    first = text_message("user", "one")
    conversation = build_conversation_context(prompt="base prompt", pinned_messages=[preload], messages=[first])
    replacement = [text_message("assistant", "rewritten"), tool_message("call-2", "done")]

    updated = replace_dynamic_messages(conversation, replacement)

    assert updated == ConversationContext(
        prompt="base prompt",
        pinned_messages=[preload],
        dynamic_entries=[
            ConversationEntry(kind="conversation", message=text_message("assistant", "rewritten")),
            ConversationEntry(kind="tool", message=tool_message("call-2", "done")),
        ],
        max_dynamic_messages=None,
        trim_dynamic_entries=None,
    )



def test_assemble_conversation_messages_keeps_pinned_messages_and_trims_dynamic_suffix() -> None:
    preload = text_message("user", "Repo policy")
    first_user = text_message("user", "one")
    first_reply = text_message("assistant", "two")
    tool_result = tool_message("call-1", "ok")

    conversation = build_conversation_context(
        prompt="base prompt",
        pinned_messages=[preload],
        messages=[first_user, first_reply, tool_result],
        max_dynamic_messages=2,
    )

    assert assemble_conversation_messages(conversation) == [preload, first_reply, tool_result]
