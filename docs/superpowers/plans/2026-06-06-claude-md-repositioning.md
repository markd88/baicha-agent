# CLAUDE.md Repositioning Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Rewrite `CLAUDE.md` so Baicha is framed as a Baicha-first personal agent project, with Helixent retained as an important but non-exclusive reference.

**Architecture:** This change is a focused documentation rewrite inside `CLAUDE.md`. The implementation updates the project identity, adds explicit decision rules for future collaboration, and preserves learning-first / rapid-build guidance while redirecting it toward Baicha’s long-term product goals.

**Tech Stack:** Markdown, existing repository guidance in `CLAUDE.md`, design spec in `docs/superpowers/specs/2026-06-06-baicha-project-direction-design.md`

---

## File Structure

- Modify: `CLAUDE.md`
  - Reframe project status from “Helixent Python reimplementation” to “Baicha-first personal agent, post-phase-one”
  - Add a dedicated project vision / current direction section
  - Rename and widen the reference section so Helixent remains important but not exclusive
  - Replace the old reimplementation-first strategy with a Baicha evolution strategy
  - Add practical engineering decision rules
  - Retune working-style sections so they support Baicha-first development
- Reference while editing: `docs/superpowers/specs/2026-06-06-baicha-project-direction-design.md`
  - Source of truth for the approved direction
- Verify with: `git diff -- CLAUDE.md`
  - Confirms the rewrite matches the intended sections and only touches the target file

### Task 1: Rewrite project identity and reference framing

**Files:**
- Modify: `CLAUDE.md:5-83`
- Reference: `docs/superpowers/specs/2026-06-06-baicha-project-direction-design.md:3-92`

- [ ] **Step 1: Re-read the approved design spec before editing**

```markdown
## Read these sections before editing `CLAUDE.md`
- 背景
- 目标
- 核心决策
- 建议的 CLAUDE.md 结构调整
```

- [ ] **Step 2: Replace the current `Project status` with a two-phase Baicha-first description**

```markdown
## Project status

Baicha has completed its first phase: rebuilding the core Helixent architecture in Python across the foundation, agent loop, coding tools, and CLI/TUI layers.

The project is now in its second phase: evolving Baicha as a Baicha-first personal agent. Helixent remains an important reference, but it is no longer the sole center of gravity for design decisions.

The goal of this repository is not to remain a perpetual reimplementation. The goal is to build a stronger Baicha.
```

- [ ] **Step 3: Insert a dedicated direction section immediately after `Project status`**

```markdown
## Project direction

The default stance for work in this repository is:
- **Baicha-first:** prioritize Baicha's own long-term product goals, capabilities, and user experience
- **Multi-reference:** actively learn from multiple strong implementations; Helixent is important, but it is only one reference among many
- **Ambitious-agent:** aim for a world-class personal agent, while still preferring changes that are concrete, iterative, and able to enter the main product path
```

- [ ] **Step 4: Rename the Helixent-only reference section into a broader reference section**

```markdown
## Important reference points

Use strong external implementations to study behavior, structure, and product decisions before introducing major changes.

Helixent remains a key reference:
- CLI entrypoint: `/Users/bytedance/ai-coding/helixent-main/src/cli/index.tsx`
- Coding agent factory: `/Users/bytedance/ai-coding/helixent-main/src/coding/agents/lead-agent.ts`
- Core agent loop: `/Users/bytedance/ai-coding/helixent-main/src/agent/agent.ts`
- Model abstraction: `/Users/bytedance/ai-coding/helixent-main/src/foundation/models/model.ts`
- Provider interface: `/Users/bytedance/ai-coding/helixent-main/src/foundation/models/model-provider.ts`
- Skills middleware: `/Users/bytedance/ai-coding/helixent-main/src/agent/skills/skills-middleware.ts`
- Todo system: `/Users/bytedance/ai-coding/helixent-main/src/agent/todos/todos.ts`
- Example tool implementation: `/Users/bytedance/ai-coding/helixent-main/src/coding/tools/bash.ts`

When Helixent is not the best fit, it is acceptable to reference other agent, coding-assistant, CLI/TUI, planning, memory, and approval implementations.
```

- [ ] **Step 5: Verify the first half of the document now reflects the new identity**

Run: `git diff -- CLAUDE.md`
Expected: the diff shows a rewritten `Project status`, a new `Project direction` section, and a broadened reference section

### Task 2: Replace reimplementation-first rules with Baicha-first execution guidance

**Files:**
- Modify: `CLAUDE.md:63-129`
- Reference: `docs/superpowers/specs/2026-06-06-baicha-project-direction-design.md:84-146`

- [ ] **Step 1: Replace `Reimplementation strategy` with an evolution strategy for phase two**

```markdown
## Evolution strategy

Do not treat Baicha as a project that must keep converging on Helixent forever.

Phase one established the Python foundation by using Helixent as the primary reference. Phase two is about strengthening Baicha itself.

Preferred direction now:
1. Preserve and strengthen the core architecture that already exists
2. Improve the main product path for agent quality, tools, memory, planning, permissions, and interaction design
3. Reuse Helixent ideas when they fit Baicha's current goals
4. Adopt better ideas from other references when they raise Baicha's ceiling
5. Favor decisions that improve Baicha's long-term product quality over decisions that only preserve historical alignment
```

- [ ] **Step 2: Add an engineering decision rules section immediately after the evolution strategy**

```markdown
## Engineering decision rules

When making design or implementation decisions in this repository:
- Ask first what makes Baicha stronger, not what makes it more similar to Helixent
- Preserve clear boundaries and long-term evolvability over mechanical source alignment
- When multiple references disagree, choose the option that best fits Baicha's long-term product direction
- It is good to propose stronger capabilities, but avoid vague expansion that does not clearly improve the main path
- Prefer work that lands in the real product path over toy slices, side experiments, or local-only detours
```

- [ ] **Step 3: Retune the working-style section so study serves Baicha rather than pure replication**

```markdown
## Working style for this repository

When implementing new functionality here:
- Study strong reference implementations before making major architectural decisions
- Preserve useful behavior and boundaries before optimizing for Python style
- Keep layer boundaries clear unless there is a strong product reason to change them
- Prefer work that directly improves Baicha's real product path over broad scaffolding
- Use `HELIXENT_REPLICA_TODO.md` as a record of first-phase and transition work, not as the sole definition of the project's identity
- When a module, milestone, or checklist item is completed, update the relevant project tracking file immediately
```

- [ ] **Step 4: Retune learning-first and rapid-build wording without removing either mode**

```markdown
## Learning-first collaboration mode

The user is still building this project for learning purposes.

When helping in this repository:
- explain why a design or code structure is chosen before suggesting what to type
- let the user manually write code whenever practical
- optimize for understanding and transfer of knowledge, not speed alone
- keep that teaching mode aligned with Baicha's real product goals rather than toy reproductions

## Current execution mode

The project is still in rapid-build mode.

When helping in this repository now:
- prioritize momentum on the main logic, architecture, and product path
- do not default to writing tests for every step
- favor changes that meaningfully improve Baicha's product quality and long-term ceiling
- do not spend time on toy slices, local-only detours, or work that exists only to mimic Helixent when Baicha needs something better
```

- [ ] **Step 5: Verify the final document reads as one coherent policy file**

Run: `git diff -- CLAUDE.md`
Expected: the diff shows the old reimplementation-centric language removed or softened, and the new Baicha-first execution guidance added in its place

### Task 3: Review the edit before later commit batching

**Files:**
- Modify: `CLAUDE.md`
- Verify: `CLAUDE.md`, `git diff -- CLAUDE.md`

- [ ] **Step 1: Read the edited `CLAUDE.md` top to bottom for consistency**

```markdown
Checklist:
- `Project status` matches phase-one-complete / phase-two-started
- `Project direction` exists and is prominent
- Helixent is still important, but not exclusive
- `Evolution strategy` and `Engineering decision rules` are present
- learning-first and rapid-build sections still exist
```

- [ ] **Step 2: Run a focused diff check on only the target file**

Run: `git diff -- CLAUDE.md`
Expected: only the intended positioning and guidance changes appear; no unrelated edits are mixed in

- [ ] **Step 3: Do not commit yet; leave the file staged or unstaged according to the user's later batching preference**

```bash
# No commit in this task.
# The user requested that CLAUDE.md changes be committed together later.
```
