from dataclasses import dataclass
from typing import Literal, TypeAlias

from foundation.messages import Message, ToolUseContent, message_from_dict, message_to_dict


@dataclass(frozen=True)
class AgentMessageEvent:
    type: Literal["message"]
    message: Message


@dataclass(frozen=True)
class AgentProgressEvent:
    type: Literal["progress"]
    phase: Literal["thinking", "tool"]
    snapshot: Message | None = None
    tool_name: str | None = None
    tool_use_id: str | None = None
    status: Literal["started", "completed"] | None = None


@dataclass(frozen=True)
class AgentToolEvent:
    type: Literal["tool"]
    status: Literal["started", "completed"]
    tool_use: ToolUseContent
    result_message: Message | None = None


AgentEvent: TypeAlias = AgentMessageEvent | AgentProgressEvent | AgentToolEvent


def agent_event_to_dict(event: AgentEvent) -> dict:
    if isinstance(event, AgentMessageEvent):
        return {
            "type": "message",
            "message": message_to_dict(event.message),
        }

    if isinstance(event, AgentProgressEvent):
        result = {
            "type": "progress",
            "phase": event.phase,
        }
        if event.snapshot is not None:
            result["snapshot"] = message_to_dict(event.snapshot)
        if event.tool_name is not None:
            result["tool_name"] = event.tool_name
        if event.tool_use_id is not None:
            result["tool_use_id"] = event.tool_use_id
        if event.status is not None:
            result["status"] = event.status
        return result

    return {
        "type": "tool",
        "status": event.status,
        "tool_use": {
            "type": "tool_use",
            "id": event.tool_use.id,
            "name": event.tool_use.name,
            "input": event.tool_use.input,
        },
        "result_message": message_to_dict(event.result_message) if event.result_message is not None else None,
    }


def agent_event_from_dict(value: dict) -> AgentEvent:
    event_type = value.get("type")

    if event_type == "message":
        message = value.get("message")
        if not isinstance(message, dict):
            raise ValueError("message event requires object `message`")
        return AgentMessageEvent(type="message", message=message_from_dict(message))

    if event_type == "progress":
        phase = value.get("phase")
        snapshot = value.get("snapshot")
        tool_name = value.get("tool_name")
        tool_use_id = value.get("tool_use_id")
        status = value.get("status")

        if phase not in {"thinking", "tool"}:
            raise ValueError(f"Unsupported progress phase: {phase!r}")
        if snapshot is not None and not isinstance(snapshot, dict):
            raise ValueError("progress event `snapshot` must be an object when present")
        if tool_name is not None and not isinstance(tool_name, str):
            raise ValueError("progress event `tool_name` must be a string when present")
        if tool_use_id is not None and not isinstance(tool_use_id, str):
            raise ValueError("progress event `tool_use_id` must be a string when present")
        if status is not None and status not in {"started", "completed"}:
            raise ValueError(f"Unsupported progress status: {status!r}")

        return AgentProgressEvent(
            type="progress",
            phase=phase,
            snapshot=message_from_dict(snapshot) if snapshot is not None else None,
            tool_name=tool_name,
            tool_use_id=tool_use_id,
            status=status,
        )

    if event_type == "tool":
        status = value.get("status")
        tool_use = value.get("tool_use")
        result_message = value.get("result_message")

        if status not in {"started", "completed"}:
            raise ValueError(f"Unsupported tool event status: {status!r}")
        if not isinstance(tool_use, dict):
            raise ValueError("tool event requires object `tool_use`")
        if result_message is not None and not isinstance(result_message, dict):
            raise ValueError("tool event `result_message` must be an object when present")

        tool_use_message = message_from_dict({"role": "assistant", "content": [tool_use]})
        tool_use_content = tool_use_message.content[0]
        if not isinstance(tool_use_content, ToolUseContent):
            raise ValueError("tool event `tool_use` must be a tool_use content block")

        return AgentToolEvent(
            type="tool",
            status=status,
            tool_use=tool_use_content,
            result_message=message_from_dict(result_message) if result_message is not None else None,
        )

    raise ValueError(f"Unsupported agent event type: {event_type!r}")
