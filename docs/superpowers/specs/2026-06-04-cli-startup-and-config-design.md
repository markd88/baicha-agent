# CLI Startup and Config Design

## Goal

Implement the first usable CLI startup path for the Python Helixent replica so the program can:

- start from the repository root entrypoint
- choose interactive mode when launched without arguments
- choose command mode when launched with arguments
- load a minimal model configuration
- initialize the configured provider
- construct a `Model`
- construct a coding agent
- enter a minimal interactive loop

This design is intentionally limited to todo 10.1 in `HELIXENT_REPLICA_TODO.md` and avoids pulling in the broader settings/bootstrap work from todo 11.

## Scope

Included in this design:

- root entrypoint forwarding into a `cli/` package
- CLI mode dispatch between interactive and command paths
- minimal config loading for model entries
- default model resolution
- provider selection and initialization
- interactive startup path that builds a coding agent
- a minimal REPL for user input and assistant text output
- tests for config resolution, provider creation, CLI dispatch, and REPL behavior

Not included in this design:

- full TUI rendering
- todo panel, approval prompt UI, ask-user-question UI, or streaming widgets
- full config/settings persistence and editing flows
- first-run bootstrap or integrity validation
- slash command filtering, matching, or skill-to-command conversion
- a complete command suite beyond a minimal management-path skeleton

## Recommended Approach

Use a thin `cli/` package that mirrors Helixent's top-level boundaries without importing its full UI complexity yet.

1. Keep the repository root `main.py` as a tiny forwarding shell.
2. Move real startup logic into `cli/main.py`.
3. Keep config parsing, provider creation, and interactive orchestration in separate focused modules.
4. Start with a minimal REPL instead of jumping directly to a TUI.
5. Treat command mode as a thin dispatch skeleton so the CLI shape is in place before the full management surface exists.

This gives the repo a real startup chain now while preserving clean seams for later TUI and settings work.

## Architecture

### Module layout

Create a new `cli/` package with these files:

- `cli/__init__.py`
- `cli/main.py`
- `cli/config.py`
- `cli/providers.py`
- `cli/interactive.py`
- `cli/repl.py`
- `cli/commands.py`

Also modify the existing root entrypoint:

- `main.py`

### Responsibilities

#### `main.py`

Repository root entrypoint only. It should forward into the CLI package and return the exit code from `cli.main.main()`.

#### `cli/main.py`

Top-level CLI controller.

Responsibilities:

- accept `argv`
- decide whether execution is interactive or command mode
- call `run_interactive()` when no args are present
- call `run_command(argv)` when args are present
- return an integer exit code

This file should not load config directly and should not construct providers itself.

#### `cli/config.py`

Defines a small config model for startup.

Recommended first-version data shapes:

- `ModelConfigEntry`
- `CliConfig`

Responsibilities:

- load the minimal CLI config source
- parse model entries into typed Python objects
- resolve the default model entry
- fail clearly when the config is empty or inconsistent

The first version only needs enough structure to support startup. It should not take on full settings-loader responsibilities yet.

#### `cli/providers.py`

Converts a `ModelConfigEntry` into a concrete provider instance.

Responsibilities:

- map a supported provider name to the matching provider class
- pass through connection values such as base URL and API key source
- raise a clear error for unsupported providers

This layer should not decide which model entry to use. It only converts one entry into one provider.

#### `cli/interactive.py`

Owns the no-argument startup flow.

Responsibilities:

- load config
- resolve the default model entry
- create the provider
- create the `Model`
- create the coding agent
- hand off to the REPL

This file is the orchestration seam that later TUI work will reuse.

#### `cli/repl.py`

Provides the first interactive shell.

Responsibilities:

- read one line of user input at a time
- ignore empty input
- exit on `/exit`
- invoke `agent.run(...)`
- render assistant text blocks back to the terminal

This should remain intentionally small. It is only a stepping stone to the later TUI milestone.

#### `cli/commands.py`

Provides the first command-mode skeleton.

Responsibilities:

- accept argv from `cli/main.py`
- support `--help` and `--version`
- optionally support a placeholder `config` command that reports not-yet-implemented status

This file exists to establish the command-mode branch, not to complete the whole command suite.

## Data Flow

The startup chain for `python main.py` without additional arguments should be:

1. The root `main.py` runs.
2. It forwards into `cli.main.main()`.
3. `cli.main.main()` sees no args and chooses interactive mode.
4. `cli.interactive.run_interactive()` loads the config.
5. `cli.config.resolve_default_model_entry()` picks the configured default model, or falls back to the first configured model.
6. `cli.providers.create_provider(entry)` creates the concrete provider instance.
7. `foundation.model.Model(...)` is constructed using the chosen model name and provider.
8. `coding.agents.create_coding_agent(...)` builds the coding agent.
9. `cli.repl.run_repl(...)` enters the minimal interactive loop.

The command-mode chain with arguments should be:

1. The root `main.py` runs.
2. It forwards into `cli.main.main(argv)`.
3. `cli.main.main()` sees one or more args and chooses command mode.
4. `cli.commands.run_command(argv)` handles the request and returns an exit code.

## Config Design

The first version should keep config deliberately small.

### Suggested shape

A startup config only needs:

- `default_model`
- `models`

Each model entry needs:

- `name`
- `provider`
- `base_url` when relevant
- `api_key_env` or equivalent environment key reference

A representative payload is:

```python
{
  "default_model": "gpt-4.1",
  "models": [
    {
      "name": "gpt-4.1",
      "provider": "openai_compatible",
      "base_url": "https://api.openai.com/v1",
      "api_key_env": "OPENAI_API_KEY",
    }
  ],
}
```

### Behavior rules

- if `default_model` is present and matches a model entry, use that entry
- if `default_model` is absent, use the first configured model entry
- if there are no configured models, raise a startup error
- if `default_model` names a missing entry, raise a startup error

This keeps failure behavior explicit and predictable.

## Provider Design

The first version should optimize for the provider path that already exists in the repo.

### Supported providers

- `openai_compatible` should be fully supported now
- `anthropic` may be parsed as a valid config value, but if the provider implementation is not ready yet, startup should fail with a clear not-implemented error instead of a vague runtime failure

### Non-goals

- provider fallback logic
- provider auto-discovery
- provider capability negotiation

The startup path should be deterministic.

## Interactive Loop Design

The first REPL should be plain and synchronous from the user's point of view.

### Behavior

- prompt for input
- skip blank lines
- on `/exit`, end the loop cleanly
- otherwise, call `await agent.run(user_text)`
- extract text content blocks from the returned assistant message
- print text to stdout

### Explicitly deferred

- streaming rendering
- partial assistant snapshots
- rich formatting
- slash command completion
- approval UI and ask-user-question UI
- todo panel rendering

Those belong to later TUI work.

## Command Mode Design

The first command-mode path only needs to establish structure.

### Minimum command behavior

- `--help` prints a small usage summary
- `--version` prints the project version
- `config` may exist as a placeholder and return a not-yet-implemented message with exit code `0`

### Why this is enough

Todo 10.1 only needs a command-mode branch, not the full management command surface. A thin skeleton keeps scope under control while making the mode split real.

## Error Handling

The first version should fail fast on startup issues.

Important startup failures:

- config source missing or unreadable
- config contains no models
- default model name does not match any model entry
- unsupported provider type
- provider initialization failure

These should produce a clear error message and a non-zero exit code. The first version should not try to repair config problems interactively.

## Testing Strategy

### `tests/test_cli_config.py`

Cover:

- default model resolves correctly when present
- first model is used when no default is configured
- empty model list raises an error
- missing named default raises an error

### `tests/test_cli_providers.py`

Cover:

- `openai_compatible` entries create the expected provider type
- unsupported providers raise a clear error

### `tests/test_cli_main.py`

Cover:

- empty argv routes to interactive mode
- non-empty argv routes to command mode
- exit codes are returned from the selected branch

### `tests/test_cli_repl.py`

Cover:

- normal input calls the agent and prints assistant text
- blank input is ignored
- `/exit` ends the loop

## Implementation Order

1. Create the `cli/` package skeleton.
2. Convert the root `main.py` into a forwarding entrypoint.
3. Implement the config dataclasses and default-model resolution.
4. Implement provider creation for the supported provider path.
5. Implement `run_interactive()` to build the model and coding agent.
6. Implement the minimal REPL.
7. Add the first command-mode skeleton.
8. Add tests for config, provider creation, dispatch, and the REPL.
9. Update `HELIXENT_REPLICA_TODO.md` after the startup chain is working.

## Tradeoffs

### Why not keep everything in `main.py`?

That would be faster for one milestone, but it would collapse the boundaries that later CLI/TUI work needs. The repo would get a runnable entrypoint sooner at the cost of cleanup later.

### Why not do full settings/config now?

That would drag todo 11 into todo 10.1 and make the startup milestone much larger than necessary. The right outcome here is a working launch path, not a finished settings system.

### Why use a minimal REPL before a TUI?

The REPL proves the startup chain end-to-end with much less surface area. It creates a stable handoff point for later TUI work instead of mixing startup and rendering complexity in one step.

## Success Criteria

This design is complete when the repo can:

- launch from the root entrypoint
- choose interactive mode with no args
- choose command mode with args
- load a minimal model configuration
- select the default model entry correctly
- initialize the configured provider
- construct a `Model`
- construct a coding agent
- enter a minimal interactive loop
- verify those behaviors with focused tests
