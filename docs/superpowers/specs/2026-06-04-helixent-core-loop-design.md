# Helixent Core Loop First-Pass Design

## Goal

Close the biggest remaining gap between the current Python replica and Helixent’s real core behavior by implementing a real provider-driven tool-calling loop instead of stopping at hosted text chat.

This slice focuses on the first Helixent-aligned core loop:
- the hosted provider returns real tool calls
- the agent executes one or more tools
- tool results are appended back into history
- the model continues for another step
- the loop is bounded by a maximum step count
- multiple tool calls in one assistant turn execute in parallel

## Why this slice now

The repository already has:
- a provider-agnostic internal message schema
- an OpenAI-compatible hosted provider
- an agent loop that can append tool results
- a direct decision to stop building toy or local-only detours and instead align with Helixent’s real architecture

The biggest missing behavior is no longer “can we call a model?” but “can the model and tool loop behave like a real coding agent?” This is the core Helixent gap.

## Scope

### In scope
- Real hosted-provider tool calling returning `ToolUseContent`
- Parsing mixed assistant output containing text plus tool calls
- Agent step loop with `max_steps`
- Parallel execution of multiple tool calls in one assistant turn
- Ordered append of tool-result messages back into history
- Tool failure surfaced back to the model as tool-result text instead of immediately aborting the whole loop

### Out of scope
- Middleware
- Progress events
- Abort/cancel support
- CLI/TUI streaming integration
- Full error policy system
- Full parity with Helixent’s event model

## Design principles

1. Keep the provider responsible for external-protocol conversion only.
2. Keep the agent responsible for step control and tool execution.
3. Execute tools concurrently, but preserve assistant-declared order when appending results to history.
4. Treat tool failures as model-visible results, not as automatic loop termination.
5. Add only the minimum loop controls needed to stop runaway behavior.

## Provider changes

### `community/openai_compatible/utils.py`
The provider conversion layer must reliably map real OpenAI-compatible responses into internal content blocks.

Required behavior:
- Parse `tool_calls` into `ToolUseContent`
- Preserve text content when text and tool calls are mixed in the same assistant message
- Treat invalid JSON arguments as a stable fallback instead of letting one malformed tool call crash the whole loop

This keeps the agent loop working entirely against internal message types and avoids leaking raw provider response shapes into agent code.

### `community/openai_compatible/openai_compatible_model_provider.py`
This provider already handles hosted text chat and stream parsing. In this slice, it must be treated as the real source of assistant tool calls.

Required behavior:
- Accept `tools` in the request payload
- Return internal assistant messages that can contain `ToolUseContent`
- Preserve mixed assistant content
- Keep the existing hosted-provider error path that includes response text for debugging

## Agent loop changes

### `agent/agent.py`
This file becomes the primary implementation target for the slice.

### 1. Add bounded step control
Add a configurable `max_steps` field to `Agent`, with a reasonable default.

Behavior:
- each model call counts as one step
- if the loop reaches `max_steps` without a terminal assistant answer, stop with a clear exception

This is the minimum guardrail needed to avoid infinite tool-call loops.

### 2. Execute tool calls in parallel
The current tool execution path is sequential. Replace one-by-one awaiting with parallel execution using `asyncio.gather(...)`.

Behavior:
- gather one task per `ToolUseContent`
- run all tool invocations concurrently for a single assistant turn
- after completion, append resulting tool messages back into history in the same order the assistant declared them

The order requirement matters because history should remain deterministic and match the semantic order of the assistant turn even though the underlying execution is concurrent.

### 3. Feed tool failures back into the model
If a tool raises an exception, do not abort the loop immediately.

Behavior:
- capture the tool error
- convert it into tool-result text
- append a normal `role="tool"` message with that error text
- let the model decide what to do next

This is closer to real coding-agent behavior than throwing out of the whole run on the first tool failure.

### 4. Continue looping after tool results
After tool execution completes, append all resulting tool messages and immediately continue to the next assistant step.

Terminal condition remains:
- if an assistant message contains no tool uses, return it as the final answer

## Message and tool schema impact

### `foundation/messages.py`
No schema expansion is required for this slice if string tool results remain sufficient.

### `foundation/tools.py`
No major new abstraction is required beyond the recently added structured `input_schema`. The current tool protocol remains acceptable for this step.

## File changes

### Primary modifications
- `agent/agent.py`
- `community/openai_compatible/utils.py`
- `community/openai_compatible/openai_compatible_model_provider.py`

### Possible secondary modifications
- `foundation/messages.py` only if a concrete tool-result limitation blocks the loop
- `foundation/tools.py` only if a schema detail turns out insufficient for real provider tool calling

### Verification files
- `tests/test_agent.py`
- `tests/test_openai_compatible_utils.py`
- `tests/test_openai_compatible_model_provider.py`

## Acceptance criteria

This slice is complete when all of the following are true:
- a hosted model can return one or more real tool calls
- provider parsing converts them into internal `ToolUseContent`
- the agent executes multiple tool calls in parallel within one assistant turn
- tool results are appended back into history in assistant-declared order
- tool failures become tool-result text instead of aborting the loop immediately
- the agent continues through multiple model/tool steps until a final assistant answer is produced
- runaway loops are stopped by `max_steps`

## Why this is the right first Helixent-aligned loop

This slice deliberately targets the core Helixent behavior without pulling in the entire surrounding system. It does not yet include middleware, events, or UI streaming, but it does implement the central spine of a real coding agent:
- think
- request tools
- act
- observe results
- continue reasoning

That is the smallest slice that is no longer a toy and is directly aligned with Helixent’s real architecture.
