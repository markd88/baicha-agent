# Foundation Model Options Design

## Goal

Add a small formal model-options abstraction to the Foundation layer so the Python replica stops passing ad hoc provider option dictionaries through the core model boundary.

This slice introduces a typed internal representation for the first shared model controls we already know we need:
- `max_tokens`
- `temperature`
- `thinking`

The goal is not to solve cross-provider configuration in full. The goal is to establish a stable internal boundary that later providers can consume and translate.

## Why this slice now

The current code already has a working model stack:
- `foundation/model.py` builds a `ModelContext`
- `foundation/model_provider.py` defines the provider boundary
- `community/openai_compatible/openai_compatible_model_provider.py` already consumes `options`

Right now that `options` field is still a loose `dict[str, Any] | None`. That is enough to get early providers working, but it is not a good Foundation boundary because:
- there is no canonical internal shape
- providers must guess which keys may appear
- future Anthropic integration will need stable access to `max_tokens` and `thinking`
- the system is still one small step away from provider-specific option sprawl

This slice fixes that boundary while the provider surface is still small.

## Scope

### In scope
- Add a Foundation-level `ModelOptions` abstraction
- Add a Foundation-level `ThinkingOptions` abstraction
- Replace loose `dict` model options in `Model` and `ModelContext`
- Add a helper that serializes model options into provider-facing dictionaries
- Update the OpenAI-compatible payload builder to consume the new abstraction
- Add focused tests for serialization and provider payload generation

### Out of scope
- Anthropic provider implementation
- Provider-specific semantic translation of `thinking`
- Full configuration validation rules
- Message-schema changes for thinking or streaming content blocks
- A broader provider capability matrix
- A generic `extra` or provider-specific options escape hatch

## Design principles

1. Keep the Foundation boundary typed, even if providers still need plain dictionaries at the edge.
2. Keep the first option set intentionally small.
3. Avoid provider-specific semantics inside the Foundation data model.
4. Let providers remain responsible for API-specific translation later.
5. Prefer a narrow stable abstraction over a large speculative one.

## Data model

Create a new file:
- `foundation/model_options.py`

### `ThinkingOptions`

Use a minimal dataclass:

```python
@dataclass
class ThinkingOptions:
    enabled: bool = True
    budget_tokens: int | None = None
```

Reasoning:
- `enabled` captures the basic on/off decision
- `budget_tokens` captures the first concrete structured field we already expect Anthropic-style thinking to need
- no provider-specific fields are introduced yet

### `ModelOptions`

Use a minimal dataclass:

```python
@dataclass
class ModelOptions:
    max_tokens: int | None = None
    temperature: float | None = None
    thinking: ThinkingOptions | None = None
```

Reasoning:
- `max_tokens` and `temperature` are already common enough to justify inclusion
- `thinking` is represented as structured data rather than a boolean so the next provider slice does not immediately force another interface change
- anything beyond these fields is intentionally deferred

## Serialization helper

Also in `foundation/model_options.py`, add a small helper:

```python
def to_provider_options(options: ModelOptions | None) -> dict[str, Any] | None:
    ...
```

Expected behavior:
- `None` in → `None` out
- omit keys whose values are `None`
- serialize `thinking` to a nested plain dictionary

Expected output shape:

```python
{
    "max_tokens": 1000,
    "temperature": 0.2,
    "thinking": {
        "enabled": True,
        "budget_tokens": 4000,
    },
}
```

This helper is deliberately generic.
It does not rename keys for Anthropic, OpenAI, or any other provider.
That translation remains a provider concern.

## Foundation boundary changes

### `foundation/model_provider.py`

Change `ModelContext.options` from:
- `dict[str, Any] | None`

to:
- `ModelOptions | None`

`ModelContext` remains the single object passed into providers. The only change is that its `options` field now carries a typed Foundation abstraction instead of an arbitrary dictionary.

### `foundation/model.py`

Change both `invoke(...)` and `stream(...)` so their `options` parameter also becomes:
- `ModelOptions | None`

`Model` remains a simple pass-through layer. It should not serialize options itself. It should only place the typed options onto `ModelContext`.

## Provider-layer changes

### `community/openai_compatible/utils.py`

Update `build_request_payload(...)` so it accepts `ModelOptions | None` and internally calls `to_provider_options(...)` before merging option values into the request payload.

This preserves the current file’s role as the payload-building layer and keeps provider request shaping out of `foundation/model.py`.

### `community/openai_compatible/openai_compatible_model_provider.py`

No broad redesign is needed.
This file should continue to:
- resolve the model name
- delegate payload construction to the utility layer
- send the request
- parse the response

The only meaningful effect of this slice is that it now consumes Foundation-defined options instead of arbitrary dictionaries.

## What this slice intentionally does not solve

### Provider-specific `thinking` translation

Anthropic may eventually want a shape closer to:

```python
{"type": "enabled", "budget_tokens": 4000}
```

OpenAI-compatible providers may ignore `thinking` entirely.

This slice does not attempt to normalize those semantics. It only ensures that the internal representation is stable and structured before provider-specific translation is added.

### Validation

This slice does not add strict validation such as:
- `max_tokens > 0`
- `0 <= temperature <= 2`
- `budget_tokens > 0`

Those checks can be added later if they become valuable, but they are not required to establish the boundary.

## File changes

### Create
- `foundation/model_options.py`

### Modify
- `foundation/model.py`
- `foundation/model_provider.py`
- `community/openai_compatible/utils.py`
- `community/openai_compatible/openai_compatible_model_provider.py` only if signature adjustments are required

### Verification files
- `tests/test_openai_compatible_utils.py`
- a new focused Foundation options test file, or an existing Foundation/provider test file if we want to keep test count small

## Test plan

### Foundation serialization tests

Verify:
1. `to_provider_options(None) -> None`
2. `ModelOptions(max_tokens=1000, temperature=0.2)` serializes as expected
3. `ThinkingOptions(enabled=True, budget_tokens=4000)` serializes into a nested dictionary under `thinking`
4. `None` fields are omitted rather than emitted as nulls

### OpenAI-compatible payload tests

Verify that `build_request_payload(...)` includes serialized options from `ModelOptions`, specifically:
- `temperature`
- `max_tokens`
- `thinking`

The OpenAI-compatible provider does not need to interpret `thinking` yet. This test only proves that the Foundation abstraction reaches the provider payload boundary intact.

## Acceptance criteria

This slice is complete when all of the following are true:
- the Foundation layer defines `ModelOptions` and `ThinkingOptions`
- `Model` and `ModelContext` no longer expose loose option dictionaries
- providers receive model options through the typed Foundation boundary
- the OpenAI-compatible payload builder serializes the typed options correctly
- tests prove the new serialization boundary works for `max_tokens`, `temperature`, and `thinking`

## Why this is the right next Foundation step

The remaining Foundation work includes richer message content and more provider conversion support, but model options is the better next slice because it strengthens a core boundary that later provider work will immediately rely on.

It is also intentionally modest: it does not redesign the provider system, it does not add speculative configuration features, and it does not block later Anthropic-specific translation. It simply replaces an ad hoc internal dictionary with a real Foundation abstraction.
