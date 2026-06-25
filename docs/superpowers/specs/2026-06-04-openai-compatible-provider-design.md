# OpenAI-Compatible Hosted Provider Design

## Goal

Add a real hosted large-model provider to the Python Helixent replica using an OpenAI-compatible chat-completions API, while keeping the foundation-layer message schema provider-agnostic.

This slice should be close to the final provider shape rather than another text-only demo. It should support non-streaming calls, streaming calls, tool schema conversion, tool-call parsing, and per-call model options.

## Why this slice now

The project already has:
- a foundation message schema
- a model/provider abstraction
- a minimal agent loop
- a real Ollama text-only provider

The next useful step is a provider that looks like a real production integration rather than a temporary demo. An OpenAI-compatible provider is the best next move because it can target OpenAI itself or any compatible hosted backend.

## Scope

### In scope
- Add an OpenAI-compatible provider package under `community/openai_compatible/`
- Support `invoke(context) -> Message`
- Support `stream(context) -> AsyncGenerator[Message]`
- Convert internal messages into OpenAI-compatible chat-completions request messages
- Convert internal tools into OpenAI-compatible function/tool definitions
- Parse assistant text responses into internal `Message`
- Parse assistant tool calls into internal `ToolUseContent`
- Convert internal `ToolResultContent` into outbound tool-role messages
- Support provider config for `base_url` and `api_key`
- Support per-call options such as `model`, `temperature`, and `max_tokens`

### Out of scope
- Approval flow
- Skills integration
- Todo integration
- Full multimodal support
- Provider-specific advanced fields beyond a small common option set
- Perfect token-usage normalization across all compatible vendors

## Design principles

1. Keep the foundation schema provider-agnostic.
2. Treat the provider as an adapter, not as a new core abstraction layer.
3. Define the provider boundary once in a shape that can also support Anthropic later.
4. Keep transport, message conversion, and stream accumulation separate.
5. Prefer a single clean chat-completions path over early generic abstractions.

## Proposed file structure

```text
community/
  openai_compatible/
    openai_compatible_model_provider.py
    utils.py
    stream_utils.py
```

### `openai_compatible_model_provider.py`
Responsibilities:
- own the HTTP client interaction
- build request payloads from `ModelContext`
- expose `invoke()` and `stream()`
- delegate schema conversion and response parsing to helpers

### `utils.py`
Responsibilities:
- convert internal `Message` values into OpenAI-compatible request messages
- convert internal tool definitions into OpenAI-compatible tool schema
- parse non-streaming assistant responses back into internal `Message`
- isolate external protocol details from the provider class

### `stream_utils.py`
Responsibilities:
- accumulate streaming chunks
- reconstruct partial assistant text
- reconstruct partial tool-call state
- emit progressively richer internal `Message` snapshots

## Foundation changes required

The current provider boundary only exposes `invoke(context) -> Message`. To support a near-final hosted provider shape, the foundation layer should be extended carefully.

### `foundation/model_provider.py`
Add:
- `options` to `ModelContext`
- `stream(context)` to the provider protocol

Recommended direction:
- `base_url` and `api_key` stay on the provider instance
- request-specific values like `model`, `temperature`, and `max_tokens` live in `ModelContext.options`

This keeps the split clean:
- provider instance config answers “where do requests go?”
- call options answer “how should this request be made?”

### `foundation/model.py`
Add a matching `stream(...)` method and pass options through without adding provider-specific fields.

## Data flow

### Non-streaming path
1. `Agent` calls `Model.invoke(...)`
2. `Model` builds a `ModelContext`
3. `OpenAICompatibleModelProvider.invoke(context)` converts the internal data into one chat-completions request
4. provider sends the HTTP request
5. `utils.py` parses the response
6. provider returns one internal `Message`

### Streaming path
1. `Agent` or later CLI code calls `Model.stream(...)`
2. provider sends a streaming chat-completions request
3. `stream_utils.py` accumulates chunks
4. accumulated state is converted into internal `Message` snapshots
5. caller receives an async stream of internal messages

## Message conversion rules

### System prompt
The current `context.prompt` should become a system message at the front of the outbound request.

### Text content
Internal `TextContent` should map to normal chat message text.

### Assistant tool calls
Internal `ToolUseContent` should map to OpenAI-compatible assistant tool-call objects.

### Tool results
Internal `ToolResultContent` should map to tool-role outbound messages linked to the matching tool-call id.

### Assistant response parsing
The parser should produce:
- a text-only `Message` when the assistant returns normal content
- a `Message` containing one or more `ToolUseContent` blocks when the assistant returns tool calls
- a mixed message if the external protocol returns both text and tool calls together

## Tool schema conversion

The provider needs structured tool definitions, so the current tool abstraction will need a more formal schema than just name/description/invoke.

Recommended direction:
- add a structured input schema field to tools
- keep execution behavior and schema definition on the same tool object for now
- let the provider convert that schema into the external `tools` payload

This is enough for provider integration without introducing a separate tool registry abstraction yet.

## Options model

Recommended initial option set in `ModelContext.options`:
- `model`
- `temperature`
- `max_tokens`
- any boolean or enum needed to toggle streaming behavior internally

Do not try to normalize every vendor-specific option now. The first version should support a small common option surface and leave room for extension.

## Error handling

The provider should raise Python exceptions rather than swallowing failures.

Recommended behavior for the first version:
- include HTTP status code and response body for non-2xx responses
- fail fast if required config such as `api_key` is missing
- fail clearly if the response shape cannot be parsed into the internal schema

Detailed exception subclasses can wait until the provider is stable.

## Why not a generic base provider yet

A shared hosted-provider base class sounds attractive, but this is still the first serious hosted integration in the Python replica. The project does not yet know which parts of OpenAI-compatible behavior and Anthropic behavior are truly common.

Adding a generic base now would likely guess at abstractions before the second provider validates them. The better move is:
- define a clean foundation boundary now
- implement one solid OpenAI-compatible provider
- extract shared pieces only after Anthropic exists too

## Acceptance criteria for this design slice

The design should be considered implemented correctly when:
- the foundation layer can express both `invoke` and `stream`
- a provider instance can be configured with `base_url` and `api_key`
- one real OpenAI-compatible backend can return a normal assistant text reply
- assistant tool calls can be parsed into internal `ToolUseContent`
- internal tool results can be converted back into outbound tool messages
- the implementation remains split across transport, conversion, and streaming helpers

## Follow-up work after this slice

- Add a demo under `demos/` for the hosted provider
- Add better usage/error visibility in the demo
- Implement Anthropic provider against the same upgraded foundation boundary
- Revisit whether shared provider utilities should be extracted
