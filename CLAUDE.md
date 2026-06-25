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
