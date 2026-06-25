# Deer-Code-First Textual TUI Rewrite

## Goal

Replace the current transitional Textual TUI with a cleaner deer-code-style terminal UI that uses one chat-first interaction path, while preserving this repo’s existing core agent/message/event abstractions.

The rewrite should keep the current multi-panel terminal shape:

- chat panel
- editor tabs
- terminal panel
- todo panel

But it should stop treating modal input flows as the primary interaction model for:

- `ask_user_question`
- tool approval

Instead, those interactions should be rendered as chat-visible pending prompts that are answered through the same main chat input used for normal conversation.

## Decision Summary

The approved direction is:

- delete or heavily rewrite the current TUI implementation rather than continuing to patch it
- follow deer-code’s `App` / controller / passive-panels structure much more closely
- preserve this repo’s core boundaries:
  - `foundation.messages.Message`
  - `agent/agent_events.py`
  - `Agent.events()`
  - `create_coding_agent(...)`
- keep the editor / terminal / todo panes as display-oriented side panels
- move approval and `ask_user_question` to a chat-driven interaction model instead of modal-first input handling

In short:

- copy deer-code’s TUI shape more literally
- do not copy deer-code’s core runtime/message protocol
- stop building complex Textual modal input flows as the default answer to interaction problems

## Why The Previous Direction Should Be Replaced

The current Textual rewrite established the right broad layout, but the interaction model drifted away from deer-code in the exact place where stability matters most.

The main issue is not the existence of panels. The main issue is that approval and `ask_user_question` were pushed into custom modal input handling that depends on:

- focus state
- Textual key routing details
- widget-specific submit behavior
- extra validation flow split across app and modal widgets

That approach created a fragile UI shape:

- harder to reason about than deer-code
- less consistent than the normal chat input path
- more likely to break on keyboard/focus edge cases
- more test-fragile than a single input-driven interaction model

The new direction fixes that by collapsing the main user interaction path back to one stable place: the chat input.

## Reference Inputs

Primary reference:

- `/Users/bytedance/ai-coding/deer-code/src/deer_code/cli/app.py`
- `/Users/bytedance/ai-coding/deer-code/src/deer_code/cli/theme.py`
- `/Users/bytedance/ai-coding/deer-code/src/deer_code/cli/components/chat/`
- `/Users/bytedance/ai-coding/deer-code/src/deer_code/cli/components/editor/`
- `/Users/bytedance/ai-coding/deer-code/src/deer_code/cli/components/terminal/`
- `/Users/bytedance/ai-coding/deer-code/src/deer_code/cli/components/todo/`

Important observation from the reference:

Deer-code’s current Textual UI is strongly chat-driven. It does not rely on a rich modal approval/question system. The app controller receives input from one main chat field, streams agent output, and mirrors tool effects into side panels. That is the pattern this rewrite should adopt.

Important difference from the reference:

This repo must keep its own core abstractions. The UI should consume:

- `foundation.messages.Message`
- `AgentEvent`

The UI should not be coupled to deer-code’s LangChain/LangGraph-native message objects.

## Scope

Included in this rewrite:

- replacing the current TUI implementation details with a deer-code-first structure
- keeping the current multi-panel layout shape
- rewriting the main app/controller flow around a single chat-first input path
- removing modal-first approval/question interaction as the primary mechanism
- introducing chat-driven pending interaction handling for approval and `ask_user_question`
- simplifying side panels so they remain display-oriented
- rewriting tests around the new interaction model
- updating `HELIXENT_REPLICA_TODO.md` so it reflects the new rewrite target rather than continued patching

Not included in this rewrite:

- replacing the agent loop
- replacing `foundation.messages.Message`
- replacing `agent/agent_events.py`
- replacing `create_coding_agent(...)`
- migrating core runtime types to deer-code’s internal message model
- redesigning non-interactive command mode
- building advanced editor features beyond what the coding workflow needs

## Architecture

### Top-level structure

The new app should still use a deer-code-style multi-panel layout:

- `Textual App`
  - header
  - footer
  - left chat column
  - right editor area
  - bottom-right tabbed region for terminal and todo

Recommended layout:

- left panel: chat transcript + input
- right panel top: editor tabs
- right panel bottom: terminal / todo tabs

This keeps the layout that already matches user expectations, but replaces the brittle interaction logic inside it.

### File boundaries

#### Keep as stable boundaries

- `foundation/messages.py`
- `agent/agent_events.py`
- `coding/agents/coding_agent.py`
- `cli/interactive.py`
- `cli/command_registry.py`

#### Rewrite heavily

- `cli/app.py`
- `cli/components/chat/*`
- `cli/components/editor/*`
- `cli/components/terminal/*`
- `cli/components/todo/*`

#### Remove as primary architecture

- `cli/components/modals/*`

These modal components should be deleted rather than treated as long-term interaction infrastructure. If the app ever needs a modal again, it should be introduced for a clearly modal use case, not as the default mechanism for approval/question flows.

#### Keep concept, allow rewrite

- `cli/theme.py`
- `cli/tui_adapter.py`

The adapter layer is still the right architectural idea, but the implementation should be rewritten to support the new chat-driven pending interaction model.

## Interaction Model

### Core rule: one main input path

All primary user interaction should flow through the chat input.

That includes:

- normal prompts
- built-in slash commands
- skill slash commands
- replies to pending approval requests
- replies to pending `ask_user_question` requests

This is the most important design constraint in the rewrite.

### Normal chat flow

1. User types into the chat input.
2. `cli/app.py` decides whether the text is:
   - a built-in slash command
   - a skill slash command
   - a normal prompt
3. Built-ins are handled locally.
4. Skills and normal prompts are routed into `agent.events(...)`.
5. Resulting `AgentEvent` values are mapped into panel updates.

### Pending interaction flow

When the coding agent requests approval or a question answer:

1. The callback bridge stores a pending interaction state inside the app.
2. The app inserts a chat-visible system message describing:
   - what is being asked
   - allowed answer forms
   - what the user should type next
3. The next chat submission is interpreted against that pending interaction state.
4. If the reply is valid:
   - resolve the future
   - clear pending interaction state
   - append a confirmation message to chat
5. If the reply is invalid:
   - append a correction/help message to chat
   - keep waiting for the next submission

This means approval/question UX becomes visible, inspectable, and consistent with the main deer-code interaction style.

### Approval UX

For approval requests, the app should render a chat system message like:

- tool name
- short explanation of allowed choices
- exact accepted replies

Recommended accepted reply vocabulary:

- `allow_once`
- `allow_always_project`
- `deny`

The app should parse only those exact values.

### Ask-user-question UX

For `ask_user_question`, the app should render the question contents into chat as a structured system message:

- question header
- question text
- numbered or clearly labeled options
- whether multi-select is allowed
- exact reply format expected

Recommended reply rules:

- single-select: one label
- multi-select: comma-separated labels

The app should validate replies using the same result-shape rules already required by the tool contract before resolving the callback future.

## Data Flow

### Startup flow

1. `cli/interactive.py` loads env/config/provider/model.
2. `cli/interactive.py` creates the coding agent using the app’s callback bridges.
3. `cli/interactive.py` loads commands from `cli/command_registry.py`.
4. `cli/interactive.py` launches the Textual app.

### Event routing flow

The app consumes `AgentEvent` values and routes them through `cli/tui_adapter.py`.

Recommended mapping:

- `AgentMessageEvent`
  - append user / assistant / tool-visible text to chat
- `AgentProgressEvent`
  - update generating/loading state
  - optionally append lightweight terminal status lines for active tools
- `AgentToolEvent`
  - file tools -> editor updates
  - `todo_write` -> todo updates
  - shell/search/list style tools -> terminal output updates

The adapter should not own pending interaction parsing. That belongs in `cli/app.py`, because it is user-input orchestration, not agent-event rendering.

## Component Responsibilities

### `ChatView`

Responsible for:

- transcript rendering
- chat input
- loading state
- input focus management
- rendering system interaction prompts cleanly alongside normal chat history

It should be the primary interaction surface.

### `EditorTabs`

Responsible for:

- opening files from tool activity
- switching active file tabs
- refreshing content after file edits
- showing current file content cleanly

It should remain subordinate to tool activity rather than becoming a separate interaction engine.

### `TerminalView`

Responsible for:

- showing command/search/list output
- showing tool activity summaries
- maintaining scrollable terminal-like history

### `TodoListView`

Responsible for:

- showing the latest todo state from `todo_write`
- preserving readability of pending / in-progress / completed items

## Slash Commands

Slash commands remain part of the rewritten UI.

Keep:

- `/help`
- `/clear`
- `/exit`
- skill-backed slash commands from `cli/command_registry.py`

They should still be handled through the same split:

- built-ins handled locally
- skill slash commands delegated through the existing requested-skill path

The difference is that slash command behavior should now be implemented in a chat-first app controller rather than split between chat widgets and modal/UI special cases.

## Migration Strategy

### Phase 1: lock the new interaction model

Before further implementation work:

- stop patching the existing modal-first approval/question flow
- declare chat-first pending interaction handling as the new target
- treat the current modal code as disposable

### Phase 2: rewrite the app controller

Rewrite `cli/app.py` so it becomes the single orchestration point for:

- chat submission
- slash command handling
- pending interaction parsing
- agent streaming lifecycle
- event routing to panels

### Phase 3: simplify panel widgets

Rebuild chat/editor/terminal/todo components so they are closer to deer-code:

- simpler responsibilities
- less hidden interaction state
- fewer widget-level hacks

### Phase 4: delete modal-first interaction code

Remove:

- modal component dependency for approval/question
- modal-specific tests
- modal-specific submit/focus logic

### Phase 5: rewrite tests

Replace current tests that assume modal-first interaction with tests that verify:

- pending approval rendered into chat
- pending question rendered into chat
- next chat input resolves the right future
- invalid replies stay pending and show correction guidance

## Testing Strategy

Keep:

- `tests/test_cli_interactive.py`
- `tests/test_cli_command_registry.py`
- `tests/test_coding_agent.py`

Rewrite app-level tests to focus on:

1. app composition
2. chat-first submission flow
3. `AgentEvent` -> panel routing
4. todo updates
5. editor refresh/open behavior
6. approval chat-reply flow
7. `ask_user_question` chat-reply flow
8. slash command behavior under pending-interaction and normal states

The most important new regression tests are:

- pending approval blocks normal prompt handling until answered
- pending question blocks normal prompt handling until answered
- valid single-select answer resolves the question future
- valid multi-select answer resolves the question future
- invalid answer keeps the interaction pending

## TODO Rewrite Requirements

`HELIXENT_REPLICA_TODO.md` should be updated to reflect that the TUI work is now a rewrite, not a continuation of the current transitional implementation.

The TUI section should explicitly track:

- deer-code-first app/controller rewrite
- chat-first interaction model
- approval chat-reply flow
- `ask_user_question` chat-reply flow
- panel simplification
- removal of modal-first interaction assumptions
- rewritten Textual integration tests

## Risks and Mitigations

### Risk: copying deer-code at the wrong layer

Problem:

- tightly coupling the UI to deer-code’s internal runtime model would damage this repo’s boundaries

Mitigation:

- preserve `Message`, `AgentEvent`, and `Agent.events()` as the contract
- only copy the TUI/controller shape

### Risk: chat-first approval/question feels too plain

Problem:

- removing modals can initially feel less flashy

Mitigation:

- optimize for clarity and correctness first
- render pending interaction messages clearly and explicitly in chat
- prefer stable UX over fancy but brittle focus-driven widgets

### Risk: rewriting wastes previous Textual work

Problem:

- parts of the current TUI will be thrown away

Mitigation:

- treat the current implementation as exploratory scaffolding that clarified what not to build
- keep any reusable layout/theme/panel ideas, but do not preserve broken interaction assumptions just because they already exist

## Acceptance Criteria

This rewrite is complete when:

- the primary interactive entrypoint launches a deer-code-first Textual app
- the app is controlled through one main chat input path
- chat, editor, terminal, and todo remain dedicated panels
- approval is handled through pending chat interaction rather than modal-first input
- `ask_user_question` is handled through pending chat interaction rather than modal-first input
- `AgentEvent` remains the UI-facing runtime contract
- slash commands still work in the rewritten app
- modal-first interaction code has been removed from the main path
- tests validate the new chat-driven interaction model
