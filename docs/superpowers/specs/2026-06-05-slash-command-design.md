# Slash Command Registry Design

## Goal

Implement todo 10.3 in `HELIXENT_REPLICA_TODO.md` so the interactive TUI can support:

- `/help`
- `/clear`
- `/exit`
- skill-to-command conversion
- command filtering and matching

The design stays focused on interactive slash commands inside the TUI. It does not try to unify all command-mode CLI behavior into the same subsystem yet.

## Scope

Included in this design:

- a unified slash-command registry for built-in commands and skill-backed commands
- parsing `/name` input in the TUI before agent submission
- built-in command behavior for `/help`, `/clear`, and `/exit`
- conversion of known skills into slash-command entries
- normalized command matching and deduplication
- filtering helpers for future slash-command hinting
- tests for registry behavior and TUI routing

Not included in this design:

- a rich autocomplete popup or cursor-aware picker
- command argument schema validation beyond minimal parsing
- merging `python main.py --help` command-mode behavior with TUI slash commands
- a full settings/bootstrap command surface
- arbitrary local command execution outside built-ins and skills

## Recommended Approach

Add a dedicated `cli/command_registry.py` module that owns command definitions, matching, help formatting, and skill-backed command loading. Keep `cli/tui.py` focused on rendering and input flow.

This mirrors the Helixent reference shape in `src/cli/tui/command-registry.ts` instead of hard-coding more command logic into `cli/tui.py`. The registry becomes the single source of truth for:

- what commands exist
- whether a command is built-in or skill-backed
- how `/help` text is formatted
- how filtering and matching work

The TUI should only ask the registry what the input means, then either:

- execute a built-in locally
- submit the prompt to the agent with `requested_skill_name`
- render an unknown-command error

## Architecture

### New module: `cli/command_registry.py`

This module should define the slash-command data model and helper functions.

Recommended types:

- `SlashCommand`
  - `name: str`
  - `description: str`
  - `type: Literal["builtin", "skill"]`
- `PromptSubmission`
  - `text: str`
  - `requested_skill_name: str | None`
- `BuiltinInvocation`
  - `name: str`
  - `args: str`

Recommended functions:

- `load_available_commands(skills_dirs: list[str] | None = None) -> list[SlashCommand]`
- `filter_commands(commands: list[SlashCommand], filter_text: str) -> list[SlashCommand]`
- `resolve_builtin_command(text: str) -> BuiltinInvocation | None`
- `format_help(commands: list[SlashCommand], target: str | None = None) -> str`
- `build_prompt_submission(text: str, commands: list[SlashCommand]) -> PromptSubmission`
- `get_slash_query(text: str) -> str | None`

Behavior rules:

- built-in commands are declared statically in this module
- skill commands are loaded from skill metadata and converted into `SlashCommand` entries
- names are normalized case-insensitively
- if a skill name collides with a built-in command, the built-in wins
- duplicate skill names are removed after normalization

### `cli/tui.py`

`cli/tui.py` should stop owning the slash-command catalog directly.

Responsibilities after this change:

- accept a `commands` list at session construction time
- call the registry parser for `/...` input
- execute built-ins locally
- route skill commands into the existing agent submission path
- render help output and unknown-command messages into the transcript

It should not:

- scan skills itself
- own the command definitions
- duplicate matching logic that already exists in the registry

### `cli/interactive.py`

Startup should load the available commands once and pass them into `TuiSession`.

Responsibilities:

- keep existing config/provider/model startup flow unchanged
- load slash commands after the coding agent is created
- pass `commands` into `TuiSession`

This keeps command discovery at startup, not during every keystroke.

## Data Flow

### Normal prompt

1. User enters text that does not start with `/`.
2. TUI treats it as a normal prompt.
3. TUI submits the text to the agent unchanged.
4. `requested_skill_name` stays `None`.

### Built-in slash command

1. User enters `/help`, `/clear`, or `/exit`.
2. TUI asks the registry to resolve the built-in.
3. TUI executes it locally.
4. No agent run happens.

Built-in behaviors:

- `/help`
  - with no argument, render grouped command help
  - with an argument like `/help clear`, show details for that one command
- `/clear`
  - clear transcript and transient streaming text
  - leave loaded commands, todos, and prompt state intact
- `/exit`
  - exit the TUI loop cleanly

### Skill-backed slash command

1. User enters text beginning with `/skill-name`.
2. TUI asks the registry whether that token matches a skill-backed command.
3. If matched, TUI builds a `PromptSubmission` with `requested_skill_name` set.
4. TUI submits the original text through the same agent execution path.
5. The coding agent handles the requested skill using its existing skill-loading path.

This preserves the current agent boundary: the TUI routes, the agent executes.

### Unknown slash command

1. User enters `/something` that matches neither a built-in nor a known skill.
2. TUI does not submit it to the agent.
3. TUI appends a transcript/system message telling the user the command is unknown and suggesting `/help`.

## Matching and Filtering

Command matching should follow these rules:

- remove a leading `/` before matching
- trim surrounding whitespace
- compare case-insensitively
- exact match wins for execution
- filtering is substring-based on normalized name and description
- ranking should prefer:
  1. names that start with the filter
  2. names that contain the filter
  3. descriptions that contain the filter

This is intentionally small but leaves a clean path for a later inline hint panel.

## UX Output

The TUI should always render a compact slash-command hint line such as:

- `[commands] /help /clear /exit`

When skill commands are loaded, `/help` should list both built-ins and skills in separate groups so the user can tell what is local behavior versus agent-dispatched behavior.

Unknown-command and help output should appear in the transcript like other user-visible feedback rather than being printed out-of-band.

## Testing

### New tests: `tests/test_cli_command_registry.py`

Cover:

- built-in command definitions exist
- built-ins and skills merge into one list
- normalization and deduplication
- built-in resolution from `/name` input
- help formatting for full list and single-command detail
- prompt submission sets `requested_skill_name` only for skill commands
- filter ranking behavior

### Updated tests: `tests/test_cli_tui.py`

Cover:

- `/help` renders command help into transcript
- `/clear` clears transcript state
- `/exit` exits the loop
- unknown slash command renders an error without calling the agent
- skill-backed slash command is submitted with the expected `requested_skill_name`

### Updated tests: `tests/test_cli_interactive.py`

Cover:

- interactive startup loads commands and passes them into `TuiSession`

## Risks and Mitigations

### Risk: `cli/tui.py` keeps growing into a mixed UI/router module

Mitigation:

- keep command definitions and matching in `cli/command_registry.py`
- keep `cli/tui.py` limited to rendering and dispatch decisions

### Risk: built-ins and skills drift into different matching rules

Mitigation:

- normalize and dedupe both through the same registry helpers
- use one help formatter for both command kinds

### Risk: slash-command work leaks into full command-mode redesign

Mitigation:

- explicitly keep `cli/commands.py` out of scope for this milestone
- limit this work to the interactive TUI path

## Acceptance Criteria

This milestone is complete when:

- `/help`, `/clear`, and `/exit` are handled through a registry-backed built-in path
- known skills appear as slash commands
- a skill slash command sets `requested_skill_name` without changing the agent loop contract
- unknown slash commands are rejected locally with a helpful message
- command filtering/matching helpers exist and are tested
- the relevant CLI/TUI tests pass
