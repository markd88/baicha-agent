# Shared Assembly and Interaction Boundary Design

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:writing-plans before touching code for this design.

**Goal:** Define the second package-boundary cleanup pass so shared agent assembly helpers and shared interaction command logic move out of product and CLI-specific modules without expanding scope into a tools refactor.

**Architecture:** This pass keeps the current top-level packages but clarifies responsibility inside them. Shared runtime assembly helpers move under `agent/assembly`, shared slash-command registry logic moves under `agent/interaction`, `coding/agents/baicha_code_agent.py` becomes thinner and more product-specific, and `cli/` becomes more of a shell that consumes shared interaction logic instead of owning it.

**Tech Stack:** Python 3.13, existing `agent` / `coding` / `cli` packages, pytest, current Textual-based interaction flow.

---

## 1. Problem

The first restructuring pass established a real initial boundary:
- shared approval primitives now live in `agent/approvals`
- the canonical coding product assembly entrypoint now lives in `coding/agents/baicha_code_agent.py`
- product interactive launch wiring now lives in `coding/interactive.py`

That pass improved the package story, but two mixed-responsibility areas still remain:

1. `coding/agents/baicha_code_agent.py` still contains shared assembly helper logic such as preload reading and default runtime input resolution.
2. `cli/command_registry.py` still owns slash-command registry logic that is conceptually reusable interaction behavior rather than CLI-shell-only behavior.

If these remain where they are, `coding/` continues to carry shared runtime knowledge and `cli/` continues to own reusable interaction rules. That makes later product agents harder to add cleanly.

## 2. Scope

This pass is intentionally narrow.

### In scope
- Move shared assembly helpers into a shared runtime area under `agent/assembly`
- Move shared slash-command registry logic into a shared interaction area under `agent/interaction`
- Thin `coding/agents/baicha_code_agent.py` so it expresses product choices instead of shared helper internals
- Keep `cli/` as a consumer of shared interaction and product launch modules
- Add or update focused tests so behavior remains unchanged

### Out of scope
- Any large `coding/tools` reorganization
- New context management or session persistence implementation
- Any provider or model abstraction redesign
- Moving product-specific approval policy out of `coding/permissions`
- Building a generic all-products agent factory
- Renaming top-level directories

## 3. Design goals

This pass should optimize for the following:

1. **High-confidence boundary cleanup**
   - Only move logic whose shared-vs-product role is already clear.
2. **No speculative abstractions**
   - Do not invent a general builder framework for future agents.
3. **Behavior preservation**
   - Keep the current coding-agent behavior and CLI interaction flow intact.
4. **Incremental product/platform separation**
   - Continue making `agent/` look like shared runtime capability space, `coding/` look like product selection space, and `cli/` look like shell/bootstrap.

## 4. Proposed module structure

### 4.1 Shared assembly helper modules

Create a small shared assembly area under `agent/assembly`.

#### `agent/assembly/runtime_context.py`
Responsibility:
- resolve working directory input
- derive default `skills_dirs`
- return normalized runtime context inputs that product assembly modules can use directly

This module should only handle runtime assembly inputs. It should not know anything about coding tools, prompts, or product-specific middleware.

#### `agent/assembly/preload.py`
Responsibility:
- read `AGENTS.md` from the working directory when present
- convert it into preload `Message` objects
- return a `list[Message]`

This module should contain the current shared preload behavior from `coding/agents/baicha_code_agent.py`.

#### `agent/assembly/shared_capabilities.py`
Responsibility:
- assemble shared runtime capabilities that are already clearly reusable
- expose a small helper for skills middleware and todo system assembly

This pass should only include capabilities that are already clearly shared:
- skills middleware
- todo system

This module should not absorb product-specific approval policy.

### 4.2 Shared interaction module

Create a shared interaction area under `agent/interaction`.

#### `agent/interaction/commands.py`
Responsibility:
- define `SlashCommand`, `BuiltinInvocation`, and `PromptSubmission`
- define builtin slash commands
- merge builtin and skill commands
- filter commands
- resolve builtin invocations
- format help output
- build prompt submission metadata

This module becomes the canonical home for slash-command registry logic.

## 5. Layer responsibilities after the pass

### 5.1 `agent/`
`agent/` continues growing into the shared runtime capability layer.

After this pass it should own:
- approvals primitives
- skills runtime
- todo runtime
- assembly helpers
- interaction registry logic

### 5.2 `coding/`
`coding/` should only express baicha-code product choices.

After this pass, `coding/agents/baicha_code_agent.py` should keep:
- the baicha-code prompt
- coding-specific tools
- coding-specific approval policy
- composition of shared helpers with product-specific choices

It should stop owning:
- shared preload logic
- default runtime context resolution
- shared capability assembly internals

### 5.3 `cli/`
`cli/` should stay as an interaction shell and bootstrap layer.

After this pass it should:
- launch the right product interactive entrypoint
- consume shared interaction registry logic
- avoid owning reusable slash-command behavior

## 6. Migration plan

### Step 1: Move shared interaction registry first
Move the current `cli/command_registry.py` logic into `agent/interaction/commands.py` first.

Reasoning:
- it is the most self-contained unit
- it has a clear reusable role
- it can be adopted through compatibility re-exports or import updates with low risk

### Step 2: Extract `runtime_context` and `preload`
Move the shared helper logic out of `coding/agents/baicha_code_agent.py` next.

Reasoning:
- these responsibilities are already clearly shared
- extracting them makes the product assembly file meaningfully thinner
- this avoids prematurely designing a broad generic agent-builder abstraction

### Step 3: Extract `shared_capabilities`
After the simpler helpers are out, centralize the shared capability assembly for:
- skills middleware
- todo system

Reasoning:
- it completes the second-pass cleanup without touching tools
- it preserves the line that approval policy remains product-specific

## 7. Compatibility strategy

This pass should prefer temporary compatibility surfaces where they reduce churn.

Examples:
- `cli/command_registry.py` may remain as a thin compatibility re-export if that keeps the diff smaller and avoids immediate large import churn
- `coding/agents/baicha_code_agent.py` should keep its public constructor stable while internal helper logic moves out

The compatibility rule is simple: preserve import surfaces where useful, but only as thin pass-throughs. Do not duplicate the real logic in two places.

## 8. Verification strategy

The purpose of this pass is boundary cleanup with behavior preservation, so verification should focus on unchanged behavior.

### Required verification targets
- `tests/test_coding_agent.py`
- `tests/test_cli_interactive.py`
- `tests/test_coding_interactive.py`
- existing slash-command / command-registry tests, migrated if needed
- focused tests for new shared assembly helpers if extraction creates logic worth testing directly

### What verification should prove
- slash command behavior remains identical after moving the registry logic
- coding agent assembly behavior remains identical after helper extraction
- interactive launch flow remains unchanged
- product-specific approval behavior remains in the product layer

## 9. Completion criteria

This pass is complete when all of the following are true:

1. `cli/` no longer owns the canonical slash-command registry implementation.
2. `coding/agents/baicha_code_agent.py` no longer implements shared preload and default runtime resolution directly.
3. `agent/` more clearly represents shared runtime capability space.
4. `coding/` more clearly represents baicha-code product-specific choices.
5. The focused verification suite passes with no behavior regressions.

## 10. Why this is the right second pass

This design continues the same strategy as the first pass:
- move only the boundaries that are already obvious
- make shared and product roles more truthful
- avoid a large conceptual jump into tools refactors or new platform abstractions

It gives the repository a cleaner shape for future work on context/session and additional products, while keeping the next change set small enough to review and verify confidently.
