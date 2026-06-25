# Context Management Target Shape Design

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:writing-plans before touching code for this design.

**Goal:** Define the P0 target shape for shared context management in `baicha-foundation` so later implementation can separate runtime context assembly from product-specific prompts and from future persistence features.

**Architecture:** This design introduces a shared context-management boundary under `agent/` that owns how model input context is described, assembled, and trimmed in memory for a single live turn sequence. Product layers such as `coding/` contribute product-specific prompt material and runtime inputs, while `cli/` remains a shell that launches the product flow without owning context assembly rules. Session, persistence, memory runtime, and subagent stitching stay out of scope so the initial shape stays small and stable.

**Tech Stack:** Python 3.13, existing `agent` / `coding` / `cli` packages, current message/content schema in `foundation`, pytest.

---

## 1. Problem

The recent boundary cleanup passes made the package layout more truthful:
- shared approval primitives now live in `agent/approvals`
- shared assembly helpers now live in `agent/assembly`
- shared slash-command interaction logic now lives in `agent/interaction`
- `coding/` is thinner and more product-specific
- `cli/` is more clearly shell/bootstrap

That cleanup created the right precondition for the next shared-runtime step, but one major P0 capability is still only implicit: context management.

Right now the codebase can assemble an agent and drive model/tool interaction, but it still lacks a clearly defined shared answer to questions like:
- what exactly counts as the model input context for a turn
- which messages are authoritative runtime history versus transient helpers
- where product prompt material enters the context
- where trimming responsibility belongs
- how later session or memory work should attach without leaking product-specific rules into the shared runtime

If this shape remains undefined, the next persistence-oriented work will likely hard-code the wrong boundaries. That would force later rework across `agent/`, `coding/`, and `cli/` at the same time.

## 2. What “target shape” means

This design does **not** mean “implement the full finished context-management system now.”

Here, **target shape** means defining the intended shared runtime structure before implementation:
- the core context concepts the runtime should work with
- the ownership boundaries between shared runtime, product layer, and shell
- the minimal in-memory flow for how context is assembled before a model call
- the interfaces that future work such as session persistence can plug into later

In short, this is the design for what context management should look like once P0 is landed, while intentionally implementing it in small steps later.

## 3. Scope

This pass is intentionally narrow.

### In scope
- Define the shared runtime concepts for model input context
- Define where context assembly responsibility belongs
- Define the minimum in-memory lifecycle of context during a live conversation
- Define where trimming hooks belong, even if trimming behavior stays simple at first
- Define explicit extension points for later session/persistence work
- Keep the design grounded in the current package layout and current message schema

### Out of scope
- Session restore or durable persistence
- Memory runtime integration
- Subagent context stitching
- Large refactors of `coding/tools`
- Provider/model API redesign
- Rewriting the core agent loop in this spec
- Sophisticated token-budget policies or advanced summarization algorithms
- Renaming top-level directories

## 4. Design goals

1. **Shared-runtime-first**
   - Context management should become a real `baicha-foundation` responsibility under `agent/`, not a side effect of product assembly.

2. **Keep product inputs explicit**
   - Product layers should contribute prompts and product-specific runtime material clearly, without owning the shared assembly rules.

3. **Keep CLI thin**
   - `cli/` should not know how context is formed. It should only bootstrap the product entrypoint.

4. **Enable later persistence without locking it in early**
   - The design should define where session/persistence attaches, but should not require persistence to exist before context management becomes useful.

5. **Prefer the smallest stable shape**
   - Start with one live in-memory conversation path and clean interfaces. Do not design for every future case up front.

## 5. Proposed ownership boundaries

### 5.1 `foundation/`
`foundation/` continues to own the low-level message/content schema and model contracts.

It should remain responsible for:
- message/content types
- model invocation contracts
- tool-use content schema already shared across the runtime

It should **not** own context-assembly policy.

### 5.2 `agent/`
`agent/` should own shared context-management behavior.

That includes:
- the shared context data shape used before a model call
- assembly of model-visible messages from runtime inputs
- trimming hooks and trimming decisions for the shared path
- boundaries for future persistence adapters

This is the core of the target shape.

### 5.3 `coding/`
`coding/` should contribute product-specific context inputs, but should not define the shared context rules.

It should own:
- the baicha-code system prompt and product-specific instructions
- product-specific tools and middleware
- product-specific preload or prompt additions only when they are genuinely product-specific

It should not decide the global shape of conversation history or trimming.

### 5.4 `cli/`
`cli/` remains bootstrap and shell only.

It should:
- load env/config/provider
- create the selected product interactive flow
- pass user input into the running product surface

It should not understand context assembly internals.

## 6. Proposed runtime concepts

The shared runtime should standardize four distinct concepts.

### 6.1 Context sources
These are the raw inputs that may contribute to model-visible context.

They fall into four buckets:
1. **System sources**
   - base system prompt
   - loaded `AGENTS.md` guidance
   - injected skill/system instructions
2. **Conversation sources**
   - user messages
   - assistant messages
3. **Tool sources**
   - tool-use messages
   - tool-result messages
4. **Runtime metadata sources**
   - turn-local metadata needed to decide assembly/trimming, but not necessarily shown to the model directly

This separation matters because not every runtime input should automatically become model-visible text.

### 6.2 Context state
The runtime should maintain a single in-memory context state for the active conversation.

At the design level, that state should represent:
- stable system inputs that frame the conversation
- ordered live conversation history
- ordered tool interaction history
- trimming metadata needed to rebuild model input consistently
- future extension fields for persistence identifiers or summaries

The important point is not the exact class name. The important point is that the runtime has **one shared authoritative state shape** instead of each product assembling ad hoc message lists.

### 6.3 Context assembler
A shared assembler under `agent/` should turn context state into the message list passed to the model.

Responsibilities:
- combine system inputs and conversation history in the correct order
- include tool-use and tool-result entries consistently
- apply trimming before model invocation
- return a model-ready `list[Message]`

This is where the runtime becomes opinionated.

### 6.4 Context policy hooks
The runtime should have clear hook points for policy decisions without embedding all future complexity on day one.

Examples:
- whether certain system inputs are always pinned
- whether old tool traffic can be trimmed before core conversation turns
- where a future summary object could replace part of raw history

The first implementation can keep these hooks minimal, but the target shape should reserve their place.

## 7. Minimal target shape

The first concrete target is a **single-conversation, in-memory context pipeline**.

That pipeline should support this shape:

1. Product assembly provides product-specific prompt inputs.
2. Shared runtime constructs or updates context state.
3. User/assistant/tool events are appended to context state in shared form.
4. Shared runtime assembles a model-ready message list from that state.
5. Shared runtime applies a simple trimming policy if needed.
6. Model invocation consumes the assembled messages.

This target shape intentionally excludes:
- loading prior history from disk
- merging context across processes
- memory retrieval
- subagent parent/child stitching

If the runtime can do this one path cleanly, later persistence work has a stable place to attach.

## 8. Message flow in the target shape

### 8.1 Before the first model call
The runtime should be able to build context from these ingredients:
- base product/system prompt
- optional shared preload messages such as `AGENTS.md`
- any active skill/system injections
- the first user message

The result is the first authoritative context state for the conversation.

### 8.2 After assistant tool use
When the assistant emits tool calls:
- the assistant message remains part of conversation history
- tool-use content is recorded as authoritative tool interaction history
- tool results are recorded in the same shared state
- the next model call is assembled from this updated state

The important design choice is that tool traffic is not a product-specific special case. It is part of shared runtime context.

### 8.3 After normal assistant replies
When the assistant replies without tools:
- the reply is appended to conversation history
- the shared context state is updated
- future trimming decisions operate over the same authoritative state

## 9. Trimming responsibility

The target shape should make trimming a shared runtime responsibility under `agent/`, not a product concern and not a CLI concern.

### Initial rule
The first implementation should use a simple policy:
- system inputs stay pinned
- recent conversation turns stay visible
- recent tool traffic stays visible when relevant to the latest turn
- older history may be dropped by a simple shared rule when limits are reached

### Why keep this simple now
The repository does not need a sophisticated summarization engine yet. What it needs is a trustworthy place where trimming decisions belong.

This means the design should define:
- where trimming is invoked
- what categories of context are eligible for trimming
- which categories are pinned by default

But it should not prescribe advanced heuristics yet.

## 10. Relationship to session and persistence

This design is intentionally the step **before** session/persistence.

Future session work should attach to the context-management layer like this:
- session loading restores shared context state
- session saving serializes shared context state or a durable representation of it
- persistence does not bypass the shared assembler or redefine message ownership

That separation is the main reason to do this work first.

If persistence lands before the context shape is defined, the repository risks encoding product-specific assumptions into durable state. This design avoids that trap.

## 11. Proposed package direction

This spec does not force exact file names, but the shared implementation direction should look roughly like this:
- `agent/context/` or an equivalent shared runtime area under `agent/`
- shared types for context state and assembly inputs
- shared assembly logic that produces model-ready messages
- clear extension points for future persistence adapters

The exact module split should be decided in the implementation plan, but the package ownership is the important part: context management belongs in shared runtime space under `agent/`.

## 12. Verification strategy

Because this step is about defining a target shape, verification for the eventual implementation should focus on behavior and boundaries rather than on broad feature expansion.

### Required verification themes
- product prompt inputs still enter the model context correctly
- tool-use and tool-result traffic remain part of shared runtime history
- `coding/` no longer owns shared context-assembly rules
- `cli/` remains bootstrap-only
- simple trimming does not break the main live conversation path

### Good first implementation checks
- focused tests around context-state assembly
- focused tests around message ordering
- focused tests around pinned vs trimmable inputs
- existing coding-agent integration tests to confirm the product path still works

## 13. Completion criteria

This design has done its job when the later implementation can satisfy all of the following:

1. There is a shared runtime-owned context state shape under `agent/`.
2. Product code contributes prompt inputs without owning context assembly rules.
3. `cli/` remains outside context-assembly responsibility.
4. Tool traffic is treated as shared runtime context, not a product-specific special case.
5. A simple in-memory trimming point exists in shared runtime.
6. Session/persistence can later attach to the shared context state instead of redefining it.

## 14. Why this is the right next step

The repository has just finished two rounds of boundary cleanup. The next sensible move is not a bigger refactor and not immediate persistence. The next sensible move is to define the missing shared runtime shape that those later capabilities depend on.

Context management is that missing shape.

By defining it now:
- `baicha-foundation` gets a clearer P0 runtime target
- later session/persistence work has a stable attachment point
- future product agents do not need to reinvent conversation assembly
- the repository keeps moving in small, boundary-first steps instead of jumping into a broad redesign
