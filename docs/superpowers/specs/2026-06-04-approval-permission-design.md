# Approval / Permission Module Design

## Goal

Recreate Helixent-style approval handling for high-risk coding tools in the Python replica. The first version should support:

- a small approval decision type
- a queue-based approval manager
- middleware interception before tool execution
- a project-wide allowlist persisted on disk
- coding agent factory wiring for the approval middleware

This design intentionally matches the reference repo's behavior before introducing finer-grained rules.

## Scope

Included in this design:

- approval decision types
- required-approval tool list
- approval persistence protocol and default file-backed implementation
- approval request queueing and response flow
- coding approval middleware
- coding agent factory integration
- focused tests for persistence, manager, middleware, and factory wiring

Not included in this design:

- command-pattern approval rules
- path-based approval rules
- global allowlists across projects
- UI rendering details for CLI/TUI approval prompts
- approval expiration or revocation UX beyond editing the project file

## Recommended Approach

Use a thin permission layer that closely mirrors Helixent:

1. `ApprovalDecision` stays limited to `deny`, `allow_once`, and `allow_always_project`.
2. Approval policy is tool-name based only for the first version.
3. `ApprovalManager` only serializes approval requests and responses.
4. `coding_approval_middleware` owns the interception flow.
5. Persistence is separated behind a protocol with a default file-backed implementation.

This keeps the main behavior aligned with the reference implementation while preserving enough structure for future expansion.

## Architecture

### Module layout

Create these files under `coding/permissions/`:

- `approval_types.py`
- `requires_approval.py`
- `approval_persistence.py`
- `approval_manager.py`
- `coding_approval_middleware.py`
- `__init__.py`

### Responsibilities

#### `approval_types.py`

Defines the approval decision type:

- `deny`
- `allow_once`
- `allow_always_project`

Use a `Literal` type alias in the first version to match the lightweight TypeScript shape.

#### `requires_approval.py`

Defines the default set of high-risk tools that require approval:

- `bash`
- `write_file`
- `str_replace`
- `apply_patch`
- `mkdir`
- `move_path`

A small helper like `requires_approval(tool_name: str) -> bool` is optional.

#### `approval_persistence.py`

Defines the persistence boundary:

- `load_allow_list(cwd: str) -> set[str]`
- `persist_allowed_tool(cwd: str, tool_name: str) -> None`

Also provides a default `FileApprovalPersistence` implementation.

The persisted shape should stay simple:

```json
{
  "allowed_tools": ["bash", "write_file"]
}
```

The first version only stores tool names. No rule objects, versions, or migrations.

#### `approval_manager.py`

Defines:

- `ApprovalRequest`
- `ApprovalManager`

`ApprovalManager` is responsible for request queueing only:

- enqueue approval requests
- expose only one active request at a time
- resolve pending callers when the user responds
- notify subscribers when the active request changes

It does not decide policy and does not persist allowlist data.

#### `coding_approval_middleware.py`

Defines:

- `AskApprovalCallback = Callable[[ToolUseContent], Awaitable[ApprovalDecision]]`
- `create_coding_approval_middleware(...)`

This middleware runs in `before_tool_use` and performs the approval flow.

## Data Flow

For a tool use such as `bash`:

1. The model emits a `tool_use` block.
2. `Agent._execute_tool_use_at_index()` invokes `before_tool_use` middleware.
3. `coding_approval_middleware` checks whether the tool is in the required-approval set.
4. If not, execution continues normally.
5. If yes, middleware loads the current project's allowlist.
6. If the tool name is already allowed for the project, execution continues normally.
7. Otherwise middleware awaits `ask_user(tool_use)`.
8. The returned decision drives one of three paths:
   - `deny`: skip execution and return a tool-result message explaining that the user denied the tool
   - `allow_once`: allow this execution only
   - `allow_always_project`: persist the tool name, then allow execution

This keeps the approval decision in the tool interception layer while preserving the existing ReAct loop.

## Deny Behavior

The Python implementation must match the current agent middleware contract, not the TypeScript shortcut.

On denial, middleware must return `BeforeToolUseResult` with:

- `skip=True`
- `result_message=<tool role message>`

The `result_message` should contain a `ToolResultContent` block associated with the intercepted `tool_use.id`. The content should explain that the user denied the tool and that the model should either choose another approach or ask the user for clarification.

This is important because the current Python agent expects a complete `Message` object when a tool is skipped.

## Persistence Design

The default persistence should be file-backed and project-scoped.

### File location

Store the allowlist in the project working directory using a small JSON file. The exact filename can be decided during implementation, but it should be:

- local to the project
- human-readable
- easy to reset manually

A good default is a hidden file such as `.helixent_permissions.json` or a repo-local equivalent.

### Behavior

- missing file: return an empty set
- existing file: parse `allowed_tools` and return a set of strings
- persist: read current file, add the tool name, write normalized JSON back

The first version does not need file locking, schema migration, or corruption recovery beyond a clear error if the file format is invalid.

## Approval Manager Design

`ApprovalManager` exists to serialize concurrent approval requests.

### Required behavior

- `ask_user(tool_use)` returns an awaitable decision
- requests are queued in arrival order
- only one request is active at a time
- `respond(decision)` resolves the active request and advances the queue
- `subscribe(callback)` receives the active request or `None` when idle

### Non-goals

- no approval policy logic
- no persistence logic
- no formatting or UI rendering logic

This keeps the manager reusable for CLI, TUI, and tests.

## Factory Integration

Extend `create_coding_agent(...)` with approval-specific dependencies:

- `ask_tool_approval: AskApprovalCallback | None = None`
- `approval_persistence: ApprovalPersistence | None = None`

Factory behavior:

- if `ask_tool_approval` is `None`, do not install approval middleware
- if `ask_tool_approval` is provided, install approval middleware
- if `approval_persistence` is not provided, create the default file-backed implementation

This keeps approval optional for tests and simple call sites while enabling the full Helixent-style path when the host supplies an approval callback.

## Testing Strategy

### Persistence tests

Cover:

- loading with no file present
- persisting a tool name
- loading persisted tool names
- repeated persistence does not duplicate entries

### Approval manager tests

Cover:

- a single queued request resolves correctly
- multiple requests are serialized in order
- subscriber sees the active request and later `None`
- queue overflow behavior if a hard cap is implemented

### Middleware tests

Cover:

- non-protected tools bypass approval
- `deny` skips execution and returns a denial tool-result message
- `allow_once` permits execution without persistence
- `allow_always_project` persists and permits execution
- persisted allowlist suppresses future approval prompts for that tool name

### Factory tests

Cover:

- approval middleware is absent when no approval callback is provided
- approval middleware is installed when an approval callback is provided
- provided persistence is threaded into middleware creation if dependency injection is exposed directly in tests

## Implementation Order

1. Add `approval_types.py`, `requires_approval.py`, and the persistence protocol.
2. Implement `FileApprovalPersistence`.
3. Implement `ApprovalManager`.
4. Implement `coding_approval_middleware`.
5. Integrate approval middleware into `create_coding_agent(...)`.
6. Add tests layer by layer.
7. Update `HELIXENT_REPLICA_TODO.md` after the module is working.

## Initial File Skeleton Plan

Start with this creation order:

1. `coding/permissions/__init__.py`
2. `coding/permissions/approval_types.py`
3. `coding/permissions/requires_approval.py`
4. `coding/permissions/approval_persistence.py`
5. `coding/permissions/approval_manager.py`
6. `coding/permissions/coding_approval_middleware.py`
7. tests for each layer
8. `coding/agents/coding_agent.py` integration changes

Within those files, write the smallest stable skeleton first:

- type aliases and constants
- protocol definitions
- class signatures
- middleware factory signature
- then behavior

## Tradeoffs

### Why not start with fine-grained rules?

Fine-grained rules would add policy complexity before the basic approval lifecycle is proven. That would move this replica away from the reference implementation and make the first working version harder to reason about.

### Why keep persistence separate from middleware?

Separating persistence keeps the middleware focused on approval flow. It also makes the file-backed implementation easy to test in isolation and easy to swap later.

### Why keep `ask_user_question` separate from approval?

Clarifying user intent and authorizing a risky tool are different interactions. Keeping them separate preserves cleaner semantics in the agent factory and future UI layers.

## Success Criteria

This design is complete when the Python replica can:

- intercept risky tool calls before execution
- ask the host for approval
- deny or allow a single use
- persist project-wide allows by tool name
- skip future prompts for persisted tool names
- wire the behavior into `create_coding_agent(...)`
- verify the behavior with focused tests
