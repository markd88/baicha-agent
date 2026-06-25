# Baicha Open-Source Cleanup Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Update the repository's public-facing docs and ignore rules so Baicha is ready for open-source release without local-only artifacts, ByteDance-identifying details, or Helixent/HelloAgents framing in public docs.

**Architecture:** This cleanup is a documentation-first rewrite across four public entry points: `.gitignore`, `CLAUDE.md`, `BAICHA_ROADMAP.md`, and `README.md`. The work should tighten the repository's public surface in order, then finish with a repo-wide verification search to confirm public-facing tracked files no longer expose local paths, company-identifying details, or old reference-project framing.

**Tech Stack:** Markdown, gitignore syntax, ripgrep, git diff

## Global Constraints

Do not restructure the runtime or product architecture.
Do not perform broad codebase renaming just because some old names still exist internally.
Do not rewrite every document in the repository if the issue is not part of the public surface.
Do not turn this cleanup pass into a deep compatibility or migration project.
Do not keep any historical-transition narrative in public docs.
Public-facing documents should not mention Helixent or HelloAgents, and should not explain Baicha through historical dependency on those projects.
Tracked files should not expose local absolute paths, company-identifying labels, or workspace-specific repository references that only make sense on one developer machine.
The pass explicitly updates `.gitignore`, `CLAUDE.md`, `BAICHA_ROADMAP.md`, and `README.md` together.

---

## File Structure

- `.gitignore` — repository-wide ignore rules for local/private artifacts only.
- `CLAUDE.md` — public project instructions describing Baicha's identity, architecture, decision rules, and collaboration mode.
- `BAICHA_ROADMAP.md` — public roadmap describing Baicha's product layering, phases, priorities, and execution order in Baicha-native language.
- `README.md` — public landing page for learners and contributors; must stay aligned with the roadmap and project instructions.

### Task 1: Narrow ignore rules to local/private artifacts only

**Files:**
- Modify: `.gitignore`
- Test: none; verify with `git check-ignore` and `git status --short`

**Interfaces:**
- Consumes: Current `.gitignore` repository rules.
- Produces: A `.gitignore` file that no longer ignores `docs/` and only ignores local/private artifacts.

- [ ] **Step 1: Replace the docs-wide ignore block**

Update `.gitignore` so the end of the file becomes exactly:

```gitignore
# Local Claude Code files
.claude/settings.local.json
```

This step removes the entire block below from the current file:

```gitignore
# Local Claude Code files
.claude/settings.local.json

# Local docs and planning artifacts
docs/
```

- [ ] **Step 2: Verify that `docs/` is no longer ignored**

Run: `git check-ignore -v docs/superpowers/specs/2026-06-25-open-source-cleanup-design.md`
Expected: no output and exit status `1`

- [ ] **Step 3: Verify that local-only files are still ignored**

Run: `git check-ignore -v .env .venv .claude/settings.local.json`
Expected output contains these three matching patterns:

```text
.gitignore:13:.env	.env
.gitignore:10:.venv	.venv
.gitignore:16:.claude/settings.local.json	.claude/settings.local.json
```

- [ ] **Step 4: Verify the working tree reflects the new public-doc posture**

Run: `git status --short -- docs .gitignore`
Expected: `.gitignore` is modified and `docs/superpowers/...` files are visible as tracked or untracked instead of silently ignored.

- [ ] **Step 5: Commit**

```bash
git add .gitignore
git commit -m "chore: stop ignoring public docs"
```

### Task 2: Rewrite `CLAUDE.md` into a Baicha-native public instructions file

**Files:**
- Modify: `CLAUDE.md`
- Test: none; verify with `rg` and `git diff --stat`

**Interfaces:**
- Consumes: The identity and scope rules from `docs/superpowers/specs/2026-06-25-open-source-cleanup-design.md`.
- Produces: A `CLAUDE.md` that describes Baicha without local paths, ByteDance-identifying details, or Helixent/HelloAgents framing.

- [ ] **Step 1: Replace the full contents of `CLAUDE.md` with the approved public version**

Write this exact file content:

```markdown
# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working in this repository.

## Project identity

Baicha is an open-source agent engineering project.

The repository should be treated as a Baicha-native codebase with its own product direction, architecture, and public-facing learning value. The project is organized as a shared platform plus product agents built on top of it.

## Project direction

The default stance for work in this repository is:
- **Baicha-brand-first:** treat `baicha` as the ecosystem brand rather than a single product layer
- **Foundation-first:** build reusable capabilities in `baicha-foundation` before specializing one product workflow
- **Product-lines-on-top:** treat `baicha-personal`, `baicha-code`, `baicha-teacher`, and future agents as products built on top of the shared platform
- **Public-open-source-first:** prefer decisions that make the repository clearer, safer, and more useful for public readers and future contributors

## Development commands

The repository currently has a Python entrypoint (`main.py` -> `cli/main.py`) and a pytest-based test suite declared in `pyproject.toml`.

Keep this section conservative: only document commands here after verifying them against the current project files and actual runtime behavior.

## Target architecture

The `baicha` ecosystem should be organized as a shared foundation plus product agents built on top:

1. `baicha-foundation` core
   - Model abstraction
   - Provider abstraction
   - Shared message/content schema
   - Tool definition and invocation contracts

2. `baicha-foundation` runtime
   - ReAct-style loop
   - Streaming model responses
   - Tool-use extraction and parallel tool execution
   - Middleware hooks around model and tool calls
   - Context management
   - Session / persistence
   - Memory runtime
   - Subagent orchestration

3. `baicha-foundation` shared capabilities
   - Skill discovery and loading
   - Todo/task tracking
   - Permission / approval flow
   - Observability
   - Config / settings / bootstrap
   - External extension surfaces for future developers

4. Product agents
   - `baicha-personal`
   - `baicha-code`
   - `baicha-teacher`
   - Future Baicha-based agent products

5. Interaction layers
   - Interactive terminal entrypoint
   - TUI surfaces
   - Future interaction surfaces

## Engineering decision rules

When making design or implementation decisions in this repository:
- Ask first what makes the Baicha ecosystem stronger, not what makes it resemble another project
- First classify a capability as `baicha-foundation` work or product-specific work before deciding where it belongs
- Move reusable agent code into `baicha-foundation` when it will likely be shared by multiple agents or external developers
- Do not let a single product workflow prematurely shape shared-platform abstractions
- Preserve clear boundaries and long-term evolvability over short-term convenience
- Favor decisions that improve Baicha's real product path over toy slices, side experiments, or local-only detours
- Keep public-facing docs and tracked artifacts suitable for open-source publication by default

## Suggested Python mapping

Unless the user asks otherwise, prefer this mapping when translating architecture ideas into Python:
- schemas and message structures: `pydantic` or `dataclasses`
- async agent loop and tool execution: `asyncio`
- concurrent tool calls: `asyncio.gather`
- CLI: `typer` or `argparse`
- terminal rendering: `rich` first, `textual` only if a richer TUI becomes necessary
- configuration: `yaml`

## Working style for this repository

When implementing new functionality here:
- Preserve useful behavior and clean layer boundaries before optimizing for style
- Prefer work that directly improves Baicha's real product path over broad scaffolding
- Use `BAICHA_ROADMAP.md` as the primary roadmap for current priorities and sequencing
- When deciding where code belongs, prefer `baicha-foundation` for reusable agent capabilities and product layers for product-specific behavior
- When a module, milestone, or checklist item is completed, update the relevant project tracking file immediately
- At the start of each new session or task, read the relevant project tracking docs first to understand current progress and priorities

## Learning-first collaboration mode

The project is being built for learning as well as product development.

When helping in this repository:
- Do not directly write implementation code unless the user explicitly asks for it
- Explain why a design or code structure is chosen before suggesting what to type
- Let the user manually write the code whenever practical
- Prefer giving the next small step, expected file, and reasoning, then wait for the user to implement it
- After the user writes code, review it, explain issues, and suggest improvements in a teaching style
- Optimize for understanding and transfer of knowledge, not speed alone
- Keep that teaching mode aligned with Baicha's real product goals rather than toy reproductions

## Current execution mode

The project is still in rapid-build mode.

When helping in this repository now:
- Prioritize momentum on the main logic, architecture, and product path
- Do not default to writing test files for every step
- Only add tests when the user explicitly asks, or when verification risk is high enough that skipping tests is likely to create confusion
- Small typos, formatting issues, or non-blocking polish problems can be deferred if they do not affect correctness
- Favor changes that meaningfully improve Baicha's product quality and long-term ceiling
- Do not spend time on toy slices, local-only detours, or public-facing wording that reintroduces historical dependency framing
```

- [ ] **Step 2: Verify that the file no longer exposes local paths or old framing**

Run: `rg -n "Bytedance|ByteDance|helixent|Helixent|HelloAgents|helloagents|/Users/" CLAUDE.md`
Expected: no output

- [ ] **Step 3: Verify that the rewrite kept the intended structure**

Run: `rg -n "^## " CLAUDE.md`
Expected output:

```text
3:## Project identity
9:## Project direction
15:## Development commands
20:## Target architecture
58:## Engineering decision rules
68:## Suggested Python mapping
76:## Working style for this repository
84:## Learning-first collaboration mode
95:## Current execution mode
```

- [ ] **Step 4: Review the size of the rewrite before moving on**

Run: `git diff --stat -- CLAUDE.md`
Expected: one modified file, with a large but contained documentation rewrite.

- [ ] **Step 5: Commit**

```bash
git add CLAUDE.md
git commit -m "docs: rewrite project instructions for open source"
```

### Task 3: Rewrite `BAICHA_ROADMAP.md` into a self-sufficient Baicha roadmap

**Files:**
- Modify: `BAICHA_ROADMAP.md`
- Test: none; verify with `rg` and `git diff --stat`

**Interfaces:**
- Consumes: The architecture and scope language established in `CLAUDE.md`.
- Produces: A `BAICHA_ROADMAP.md` that describes Baicha's layers, phases, and next work without Helixent/HelloAgents framing.

- [ ] **Step 1: Replace the full contents of `BAICHA_ROADMAP.md` with the approved public roadmap**

Write this exact file content:

```markdown
# Baicha Roadmap

## 1. Purpose

### 1.1 What the Baicha ecosystem is
`baicha` is the top-level brand for an agent ecosystem that includes a shared platform and multiple product agents.

### 1.2 What baicha-foundation is
`baicha-foundation` is the reusable shared platform that should hold common agent runtime and shared capabilities.

### 1.3 What the product agents are
Product agents such as `baicha-personal`, `baicha-code`, and `baicha-teacher` should be treated as products built on top of `baicha-foundation` rather than as the foundation itself.

### 1.4 Why this roadmap exists
This roadmap defines the current priorities, product layering, and execution order for Baicha as an open-source agent engineering project.

## 2. Product layering

### 2.1 baicha as the top-level brand
The `baicha` name should be used for the ecosystem as a whole rather than for only one layer.

### 2.2 baicha-foundation as the shared platform
`baicha-foundation` should own the reusable runtime, shared capabilities, and extension surfaces that can support multiple official products and outside developers.

### 2.3 Product agents on top of the foundation
`baicha-personal`, `baicha-code`, `baicha-teacher`, and future agents should own product-specific workflows, UX, and specialization on top of the shared platform.

### 2.4 Rule of thumb
If a capability is needed by most or all agents, or is likely to be useful for outside developers building on the platform, it belongs in `baicha-foundation` first. If a capability mainly serves one product workflow, it belongs in that product layer.

## 3. Planning principles

### 3.1 Baicha-first planning
Roadmap decisions should strengthen Baicha's long-term platform and product quality rather than imitate another project's structure.

### 3.2 Foundation-first planning
Shared runtime and capability work should land before deeper product specialization when that shared work clearly benefits multiple agents.

### 3.3 Product clarity
Product-specific behavior should stay in product layers unless it is broadly reusable.

### 3.4 Public-open-source clarity
Roadmap language should stay understandable to public readers without relying on historical-transition context.

## 4. Current baseline

### 4.1 Existing foundation work
The repository already has a Python foundation for messages, tools, model abstractions, provider interfaces, and middleware.

### 4.2 Existing runtime and assembly
The repository already has an agent loop, tool execution flow, coding-agent assembly work, and early interaction wiring.

### 4.3 Existing shared capability groundwork
The repository already has early versions of skills, todo tracking, approvals, coding tools, and TUI integration.

### 4.4 What is still missing
The main missing work is to consolidate reusable agent code into `baicha-foundation`, strengthen the shared platform runtime, and then build product-specific layers on top of it.

## 5. Phase roadmap

### 5.1 P0 — baicha-foundation runtime shape
Goal: strengthen the minimum shared runtime needed by many agents before further specialization.

#### 5.1.1 Context management
- [ ] Define history management boundaries
- [ ] Define context builder responsibilities
- [ ] Add token budgeting strategy
- [ ] Add truncation or compaction policy
- [ ] Define how system, skill, memory, and working context are assembled
- [ ] Define tool-result inclusion policy

#### 5.1.2 Session / persistence
- [ ] Define the session data model
- [ ] Add save and restore flow
- [ ] Add interrupted-session recovery
- [ ] Add environment consistency checks
- [ ] Add tool, schema, or config drift checks
- [ ] Define persistence storage layout

#### 5.1.3 Exit criteria
- [ ] Long-running single-agent sessions remain usable under context pressure
- [ ] Sessions can be saved and restored reliably
- [ ] Restored sessions preserve enough runtime state to continue useful work

### 5.2 P1 — baicha-foundation intelligence
Goal: let `baicha-foundation` coordinate longer-lived and more capable agent work on top of the shared foundation.

#### 5.2.1 Subagent orchestration
- [ ] Define task decomposition model
- [ ] Define subagent lifecycle
- [ ] Add isolated context per subagent
- [ ] Define parent-child result summarization
- [ ] Define coordination rules between parent and subagents
- [ ] Define tool and permission boundaries for subagents

#### 5.2.2 Memory runtime
- [ ] Define working-memory versus long-term-memory roles
- [ ] Define memory write policy
- [ ] Define memory retrieval and injection policy
- [ ] Define project memory versus user memory boundaries
- [ ] Define freshness and invalidation rules

#### 5.2.3 Exit criteria
- [ ] Parent agents can delegate bounded tasks and recover usable results
- [ ] Memory can be written, retrieved, and injected without collapsing context quality
- [ ] Subagents and memory preserve clear runtime boundaries

### 5.3 P2 — baicha-foundation common capabilities
Goal: harden the reusable product-facing capabilities that should remain in `baicha-foundation`.

#### 5.3.1 Skills runtime refinement
- [ ] Refine skill discovery and loading rules
- [ ] Refine skill prompting and invocation behavior
- [ ] Clarify where shared skills end and product-specific skills begin

#### 5.3.2 Todo and task runtime refinement
- [ ] Refine task state model
- [ ] Refine task update and rendering behavior
- [ ] Clarify how todo systems interact with planning and subagents

#### 5.3.3 Observability
- [ ] Define runtime traces and logs that matter for agent quality
- [ ] Clarify observability hooks around model and tool calls

#### 5.3.4 Config, settings, and bootstrap
- [ ] Refine config loading and writing
- [ ] Refine startup checks
- [ ] Refine bootstrap flow for shared platform setup

#### 5.3.5 Provider integration refinement
- [ ] Complete the shared provider path that Baicha needs on the main product path
- [ ] Keep provider integration aligned with shared runtime abstractions rather than coding-only needs

#### 5.3.6 Exit criteria
- [ ] Shared product capabilities are coherent enough to support multiple agent products
- [ ] `baicha-foundation` can evolve without being tightly coupled to any one product decision

### 5.4 P3 — product agents
Goal: build product agents such as `baicha-personal`, `baicha-code`, and `baicha-teacher` on top of `baicha-foundation`.

#### 5.4.1 baicha-personal
- [ ] Define the default general-purpose agent workflow
- [ ] Define the baseline user experience for the official general agent
- [ ] Keep product behavior separate from shared platform responsibilities

#### 5.4.2 baicha-code
- [ ] Define repo exploration workflow
- [ ] Define edit, patch, diff, and review workflow
- [ ] Define coding-task planning workflow
- [ ] Refine repo-aware tools and coding-oriented UX
- [ ] Define the primary product direction for `baicha-code`

#### 5.4.3 baicha-teacher and future product agents
- [ ] Define product-specific workflows without moving shared logic out of `baicha-foundation`
- [ ] Add product-specific UX only where it creates real product differentiation
- [ ] Reuse shared runtime and capability layers by default

#### 5.4.4 Exit criteria
- [ ] Product agents have clear boundaries as Baicha-based products
- [ ] Product-specific needs do not unnecessarily leak back into `baicha-foundation`

## 6. Near-term execution order

### 6.1 Immediate next planning targets
1. Define the P0 context-management target shape for `baicha-foundation`
2. Define the P0 session and persistence target shape for `baicha-foundation`
3. Break P0 into implementation-sized plans
4. Implement P0 before expanding product-agent scope

### 6.2 What should not be expanded yet
Do not grow product-specific complexity before `baicha-foundation` is strong enough to support it cleanly.
```

- [ ] **Step 2: Verify that the roadmap no longer contains old framing**

Run: `rg -n "Bytedance|ByteDance|helixent|Helixent|HelloAgents|helloagents|replica|replacement|replaces the old" BAICHA_ROADMAP.md`
Expected: no output

- [ ] **Step 3: Verify the roadmap section structure**

Run: `rg -n "^## " BAICHA_ROADMAP.md`
Expected output:

```text
3:## 1. Purpose
16:## 2. Product layering
30:## 3. Planning principles
41:## 4. Current baseline
53:## 5. Phase roadmap
129:## 6. Near-term execution order
```

- [ ] **Step 4: Review the rewrite footprint**

Run: `git diff --stat -- BAICHA_ROADMAP.md`
Expected: one modified file, with a contained roadmap rewrite and no unrelated files changed.

- [ ] **Step 5: Commit**

```bash
git add BAICHA_ROADMAP.md
git commit -m "docs: rewrite roadmap for open source"
```

### Task 4: Align `README.md` with the public Baicha-first story and verify repo-wide public wording

**Files:**
- Modify: `README.md`
- Verify: `CLAUDE.md`, `BAICHA_ROADMAP.md`, `.gitignore`
- Test: none; verify with `rg`, `git diff --stat`, and `git status --short`

**Interfaces:**
- Consumes: The Baicha-only identity established in `CLAUDE.md` and `BAICHA_ROADMAP.md`.
- Produces: A `README.md` whose wording stays aligned with the new public docs, plus a clean repo-wide verification pass over public-facing tracked files.

- [ ] **Step 1: Replace the `Current Direction` section in `README.md`**

Replace this block:

```markdown
## Current Direction

Baicha started by rebuilding core ideas from strong reference projects in Python. The current direction is broader: strengthen the shared foundation first, then evolve more distinct agent products and learning paths on top of it.

That means this repository is not frozen as a replica. It is an active project with a roadmap, a growing architecture, and room for serious study.
```

With this block:

```markdown
## Current Direction

Baicha is being developed as a serious open-source agent engineering project with a shared platform, product direction, and explicit roadmap.

The current direction is to strengthen the shared foundation first, then evolve more distinct agent products and learning paths on top of it.

That means this repository should be read as an active project with a roadmap, a growing architecture, and room for serious study.
```

- [ ] **Step 2: Verify that the README no longer implies historical dependency framing**

Run: `rg -n "Bytedance|ByteDance|helixent|Helixent|HelloAgents|helloagents|replica|started by rebuilding core ideas" README.md`
Expected: no output

- [ ] **Step 3: Run the final public-surface verification search**

Run: `rg -n "Bytedance|ByteDance|helixent|Helixent|HelloAgents|helloagents|/Users/" README.md CLAUDE.md BAICHA_ROADMAP.md .gitignore`
Expected: no output

- [ ] **Step 4: Review the final documentation footprint**

Run: `git diff --stat -- .gitignore CLAUDE.md BAICHA_ROADMAP.md README.md`
Expected output shape:

```text
 .gitignore         | ...
 BAICHA_ROADMAP.md  | ...
 CLAUDE.md          | ...
 README.md          | ...
 4 files changed, ... insertions(...), ... deletions(...)
```

Then run: `git status --short -- .gitignore CLAUDE.md BAICHA_ROADMAP.md README.md docs/superpowers/specs/2026-06-25-open-source-cleanup-design.md docs/superpowers/plans/2026-06-25-open-source-cleanup.md`
Expected: only the intended docs and ignore files appear.

- [ ] **Step 5: Commit**

```bash
git add .gitignore CLAUDE.md BAICHA_ROADMAP.md README.md
git commit -m "docs: prepare public-facing project materials"
```

## Self-Review

### Spec coverage
- `.gitignore` cleanup for public-doc tracking behavior: covered by Task 1.
- `CLAUDE.md` rewrite into a pure Baicha project-instructions document: covered by Task 2.
- `BAICHA_ROADMAP.md` rewrite into a pure Baicha roadmap document: covered by Task 3.
- `README.md` cleanup so its public language matches the new Baicha-first positioning: covered by Task 4.
- Final search for ByteDance / Helixent / HelloAgents mentions in public-facing tracked files: covered by Task 4 Step 3.

### Placeholder scan
- No `TBD`, `TODO`, or deferred implementation markers remain.
- Every edit step includes the exact replacement content or full file content.
- Every verification step includes an exact command and expected output.

### Type consistency
- Document dependencies are consistent: Task 2 establishes Baicha-only identity, Task 3 reuses that identity in the roadmap, and Task 4 verifies README alignment against the updated public docs.
- Verification commands consistently use the same forbidden-term set: `Bytedance|ByteDance|helixent|Helixent|HelloAgents|helloagents`, plus `/Users/` where local path exposure matters.
