from community.openai_compatible.stream_utils import StreamAccumulator
from foundation.messages import Message, TextContent, ThinkingContent, TokenUsage, ToolUseContent


def test_stream_accumulator_accumulates_text_and_marks_snapshot_streaming():
    accumulator = StreamAccumulator()

    accumulator.push({"choices": [{"delta": {"content": "Hel"}}]})
    accumulator.push({"choices": [{"delta": {"content": "lo"}}]})

    assert accumulator.snapshot() == Message(
        role="assistant",
        content=[TextContent(type="text", text="Hello")],
        streaming=True,
    )


def test_stream_accumulator_withholds_incomplete_tool_calls_until_final():
    accumulator = StreamAccumulator()

    accumulator.push(
        {
            "choices": [
                {
                    "delta": {
                        "tool_calls": [
                            {
                                "index": 0,
                                "id": "call-1",
                                "function": {
                                    "name": "read_file",
                                    "arguments": '{"path": ',
                                },
                            }
                        ]
                    }
                }
            ]
        }
    )

    assert accumulator.snapshot() == Message(role="assistant", content=[], streaming=True)

    accumulator.push(
        {
            "choices": [
                {
                    "delta": {
                        "tool_calls": [
                            {
                                "index": 0,
                                "function": {
                                    "arguments": '"a.txt"}',
                                },
                            }
                        ]
                    }
                }
            ]
        }
    )

    assert accumulator.snapshot(final=True) == Message(
        role="assistant",
        content=[
            ToolUseContent(
                type="tool_use",
                id="call-1",
                name="read_file",
                input={"path": "a.txt"},
            )
        ],
    )


def test_stream_accumulator_accumulates_thinking_and_usage_on_final_chunk():
    accumulator = StreamAccumulator()

    accumulator.push({"choices": [{"delta": {"reasoning_content": "think ", "content": "Hel"}}]})
    accumulator.push({"choices": [{"delta": {"reasoning_content": "more", "content": "lo"}}]})
    accumulator.push(
        {
            "choices": [],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
        }
    )

    assert accumulator.snapshot(final=True) == Message(
        role="assistant",
        content=[
            ThinkingContent(type="thinking", thinking="think more"),
            TextContent(type="text", text="Hello"),
        ],
        usage=TokenUsage(prompt_tokens=10, completion_tokens=5, total_tokens=15),
        streaming=False,
    )
