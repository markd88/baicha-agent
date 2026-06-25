# Baicha Open-Source Cleanup Design

## Background

Baicha is being prepared for public open-source release.

The repository should read as a self-contained Baicha project rather than a local workspace, a company-tied codebase, or a project that still depends on external historical framing to explain itself.

The first cleanup pass should therefore focus on public-facing material and obvious publication risks:
- remove local-only tracking behavior that hides public docs,
- remove ByteDance-identifying details from tracked content,
- remove Helixent and HelloAgents framing from public-facing docs when Baicha's own roadmap and positioning are already sufficient.

This is a documentation and repo-hygiene cleanup pass, not a runtime feature project.

## Goals

1. Make the repository safe and coherent for public open-source release.
2. Make public docs describe Baicha in Baicha-native terms only.
3. Ensure tracked docs are public by default rather than hidden by broad local ignore rules.
4. Remove obvious local-path and company-identifying details from tracked files.
5. Deliver a clean first pass without expanding scope into unrelated refactors.

## Non-goals

1. Do not restructure the runtime or product architecture.
2. Do not perform broad codebase renaming just because some old names still exist internally.
3. Do not rewrite every document in the repository if the issue is not part of the public surface.
4. Do not turn this cleanup pass into a deep compatibility or migration project.
5. Do not keep any historical-transition narrative in public docs.

## Scope

### In scope

- `.gitignore` cleanup for public-doc tracking behavior
- `CLAUDE.md` rewrite into a pure Baicha project-instructions document
- `BAICHA_ROADMAP.md` rewrite into a pure Baicha roadmap document
- `README.md` cleanup so its public language matches the new Baicha-first positioning
- small, low-risk public-facing wording fixes when they clearly remove open-source risk or inconsistency

### Out of scope

- broad implementation changes in Python source files
- deep renaming of internal persistence file names or test fixtures unless separately approved
- deleting or reworking every historical artifact file in the repo
- broader branding, legal, licensing, or release-process work beyond this cleanup pass

## Core decisions

### 1. Public docs must become Baicha-only

Public-facing documents should not mention Helixent or HelloAgents, and should not explain Baicha through historical dependency on those projects.

The public narrative should stand on its own:
- what Baicha is,
- how Baicha is structured,
- what Baicha is building next,
- how contributors or learners should understand the repo.

This includes removing transition phrases such as:
- replacing an older framing,
- evolving from a replica,
- using prior projects as the main explanation for current direction.

### 2. Local-only content must not shape tracked repo behavior

The current `.gitignore` ignores the entire `docs/` directory. That is appropriate for private scratch work, but it is too broad for an open-source repository because it hides public design and planning artifacts by default.

The first-pass cleanup should change the rule so that only truly local/private artifacts remain ignored. Public docs should be tracked by default.

### 3. ByteDance-identifying details must be removed from tracked content

Tracked files should not expose:
- local absolute paths,
- company-identifying labels,
- workspace-specific repository references that only make sense on one developer machine.

If a document needs to talk about external context, it should do so in generic open-source language rather than through personal or company-specific file paths.

### 4. The first pass should prioritize the public surface

This pass should optimize for what an external reader sees first:
- README
- roadmap
- collaboration instructions
- ignore rules affecting tracked public files

Internal technical debt that is not part of that surface can be noted for later instead of being forced into this cleanup.

## File-by-file design

### `.gitignore`

Change the open-source posture from "ignore public docs" to "ignore only local/private artifacts."

Expected direction:
- keep ignores for `.env`, virtual environments, cache/build output, and local Claude settings,
- remove the blanket `docs/` ignore,
- avoid introducing new broad ignores unless they are clearly local-only.

### `CLAUDE.md`

Rewrite `CLAUDE.md` as a Baicha-native project instructions document.

It should:
- describe Baicha as an open-source agent engineering project,
- define the ecosystem structure around `baicha-foundation` and product agents,
- define engineering decision rules without referring to Helixent or HelloAgents,
- preserve the useful collaboration rules already validated in this repo,
- avoid local paths, reference-repo sections, and historical-transition framing.

It should not:
- list local clone paths,
- describe outside projects as canonical references,
- frame current work as replica-following,
- retain "phase-one history" explanations in the public version.

### `BAICHA_ROADMAP.md`

Rewrite the roadmap as a self-sufficient Baicha roadmap.

It should:
- explain Baicha's product layering and priorities directly,
- define phases in Baicha-native language,
- describe current gaps and next execution order without reference-project comparisons,
- remain concrete enough to guide future planning work.

It should not:
- explain itself as a replacement for older reference framing,
- compare success to Helixent parity,
- keep sections whose main purpose is to narrate historical transition.

### `README.md`

Keep the current public-audience orientation, but align it with the new open-source posture.

It should:
- keep the serious, learning-oriented, portfolio-relevant positioning,
- describe Baicha as a real open-source project for studying agent engineering,
- stay consistent with the new roadmap and collaboration docs,
- avoid implying that understanding Baicha requires knowledge of older reference projects.

It should not:
- reintroduce historical framing through "started from" language,
- conflict with the roadmap or `CLAUDE.md` about what Baicha is now.

## Implementation strategy

The cleanup should proceed in a narrow, high-signal order:

1. Fix `.gitignore` so public docs are not hidden.
2. Rewrite `CLAUDE.md` because it contains the highest concentration of local paths and old framing.
3. Rewrite `BAICHA_ROADMAP.md` to match the new public story.
4. Make focused README adjustments to keep all public docs aligned.
5. Perform one last repo-wide search for ByteDance / Helixent / HelloAgents mentions in public-facing tracked files and decide whether anything small should still be cleaned.

This order keeps the public-document contract consistent from top-level instructions through roadmap through README.

## Acceptance criteria

The cleanup pass is successful when all of the following are true:

1. `.gitignore` no longer ignores the whole `docs/` directory.
2. `CLAUDE.md` contains no local absolute paths and no Helixent / HelloAgents framing.
3. `BAICHA_ROADMAP.md` contains no Helixent / HelloAgents framing.
4. `README.md` remains aligned with the serious Baicha-first public positioning.
5. Public-facing tracked docs do not expose obvious ByteDance-identifying details.
6. The pass does not spill into unrelated runtime refactors.

## Risks and tradeoffs

### Risk: over-cleaning useful internal context

Removing all historical framing from public docs may reduce short-term context for contributors who knew the earlier repository state.

Decision: accept this tradeoff. Public clarity and open-source coherence matter more in this pass.

### Risk: scope creep into code-level renaming

Repo-wide searches will likely reveal deeper legacy names inside implementation files.

Decision: do not automatically expand into code renaming unless the issue is both publicly visible and very low risk to fix in the same pass.

### Risk: document drift between top-level files

Rewriting only one public document would create contradictions.

Decision: this pass explicitly updates `.gitignore`, `CLAUDE.md`, `BAICHA_ROADMAP.md`, and `README.md` together.

## Expected result

After this cleanup pass, an external reader should see a repository that:
- presents itself as Baicha from the first file they read,
- does not expose local-only or company-specific tracked content,
- uses its own roadmap and collaboration rules to explain current direction,
- feels ready to be treated as a real open-source project rather than a private transition workspace.
