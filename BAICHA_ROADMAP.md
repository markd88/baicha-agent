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
