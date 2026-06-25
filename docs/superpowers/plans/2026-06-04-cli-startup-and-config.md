# CLI Startup and Config Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add the first real CLI startup chain so the repo can launch from `main.py`, choose interactive versus command mode, load a minimal model config, initialize a provider, build a coding agent, and enter a minimal REPL.

**Architecture:** Add a focused `cli/` package that separates top-level dispatch, config loading, provider creation, interactive orchestration, REPL behavior, and command-mode dispatch. Keep the first version small and OpenAI-compatible-first so the startup chain is runnable now without dragging in the broader settings/bootstrap or TUI milestones.

**Tech Stack:** Python 3.13, `asyncio`, `dataclasses`, `pathlib`, JSON config loading, existing `foundation` model/provider abstractions, existing `coding.agents.create_coding_agent`, `pytest`.

---

## File Structure

### New files

- `cli/__init__.py` — marks the new CLI package and re-exports the top-level `main` function if desired.
- `cli/main.py` — routes between interactive mode and command mode and returns exit codes.
- `cli/config.py` — defines `CliConfig` and `ModelConfigEntry`, loads startup config, and resolves the default model entry.
- `cli/providers.py` — converts a `ModelConfigEntry` into a concrete provider instance.
- `cli/interactive.py` — orchestrates config loading, provider/model construction, coding-agent creation, and REPL handoff.
- `cli/repl.py` — implements the minimal terminal loop and assistant text rendering.
- `cli/commands.py` — implements the first command-mode skeleton for `--help`, `--version`, and placeholder `config` handling.
- `tests/test_cli_config.py` — verifies config parsing and default-model resolution behavior.
- `tests/test_cli_providers.py` — verifies provider dispatch behavior.
- `tests/test_cli_main.py` — verifies argv-based dispatch and exit codes.
- `tests/test_cli_repl.py` — verifies the minimal REPL loop.

### Modified files

- `main.py` — convert the repository root entrypoint into a forwarding shell.
- `HELIXENT_REPLICA_TODO.md` — mark todo 10.1 items complete after verification passes.

---

### Task 1: Add the CLI config model and default-model resolution

**Files:**
- Create: `cli/config.py`
- Create: `tests/test_cli_config.py`

- [ ] **Step 1: Write the failing config tests**

```python
import json
from pathlib import Path

import pytest

from cli.config import CliConfig, ModelConfigEntry, load_config, resolve_default_model_entry


def write_config(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload))


def test_resolve_default_model_entry_prefers_named_default() -> None:
    config = CliConfig(
        default_model="gpt-4.1",
        models=[
            ModelConfigEntry(name="claude-3", provider="anthropic"),
            ModelConfigEntry(name="gpt-4.1", provider="openai_compatible"),
        ],
    )

    entry = resolve_default_model_entry(config)

    assert entry.name == "gpt-4.1"
    assert entry.provider == "openai_compatible"


def test_resolve_default_model_entry_falls_back_to_first_model() -> None:
    config = CliConfig(
        default_model=None,
        models=[
            ModelConfigEntry(name="first-model", provider="openai_compatible"),
            ModelConfigEntry(name="second-model", provider="anthropic"),
        ],
    )

    entry = resolve_default_model_entry(config)

    assert entry.name == "first-model"


def test_resolve_default_model_entry_raises_for_missing_named_default() -> None:
    config = CliConfig(
        default_model="missing-model",
        models=[ModelConfigEntry(name="gpt-4.1", provider="openai_compatible")],
    )

    with pytest.raises(ValueError, match="Default model 'missing-model' not found"):
        resolve_default_model_entry(config)


def test_resolve_default_model_entry_raises_for_empty_models() -> None:
    config = CliConfig(default_model=None, models=[])

    with pytest.raises(ValueError, match="No models configured"):
        resolve_default_model_entry(config)


def test_load_config_reads_json_config_file(tmp_path: Path) -> None:
    config_path = tmp_path / "config.json"
    write_config(
        config_path,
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
        },
    )

    config = load_config(config_path)

    assert config.default_model == "gpt-4.1"
    assert config.models == [
        ModelConfigEntry(
            name="gpt-4.1",
            provider="openai_compatible",
            base_url="https://api.openai.com/v1",
            api_key_env="OPENAI_API_KEY",
        )
    ]
```

- [ ] **Step 2: Run the config tests to verify they fail before implementation**

Run: `uv run pytest tests/test_cli_config.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'cli'`.

- [ ] **Step 3: Implement the config dataclasses and helpers**

```python
# cli/config.py
import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ModelConfigEntry:
    name: str
    provider: str
    base_url: str | None = None
    api_key_env: str | None = None


@dataclass(frozen=True)
class CliConfig:
    default_model: str | None
    models: list[ModelConfigEntry]


def load_config(config_path: str | Path) -> CliConfig:
    payload = json.loads(Path(config_path).read_text())
    raw_models = payload.get("models", [])
    if not isinstance(raw_models, list):
        raise ValueError("Config field `models` must be a list")

    models = [
        ModelConfigEntry(
            name=model["name"],
            provider=model["provider"],
            base_url=model.get("base_url"),
            api_key_env=model.get("api_key_env"),
        )
        for model in raw_models
    ]
    default_model = payload.get("default_model")
    if default_model is not None and not isinstance(default_model, str):
        raise ValueError("Config field `default_model` must be a string when present")
    return CliConfig(default_model=default_model, models=models)


def resolve_default_model_entry(config: CliConfig) -> ModelConfigEntry:
    if not config.models:
        raise ValueError("No models configured")
    if config.default_model is None:
        return config.models[0]

    for entry in config.models:
        if entry.name == config.default_model:
            return entry
    raise ValueError(f"Default model {config.default_model!r} not found")
```

- [ ] **Step 4: Run the config tests to verify the implementation passes**

Run: `uv run pytest tests/test_cli_config.py -v`
Expected: PASS with five passing tests.

- [ ] **Step 5: Commit the config layer**

```bash
git add cli/config.py tests/test_cli_config.py
git commit -m "feat: add cli config loading"
```

### Task 2: Add provider creation for startup entries

**Files:**
- Create: `cli/providers.py`
- Create: `tests/test_cli_providers.py`

- [ ] **Step 1: Write the failing provider tests**

```python
import pytest

from cli.config import ModelConfigEntry
from cli.providers import create_provider
from community.openai_compatible_model_provider import OpenAICompatibleModelProvider


def test_create_provider_builds_openai_compatible_provider() -> None:
    entry = ModelConfigEntry(
        name="gpt-4.1",
        provider="openai_compatible",
        base_url="https://api.openai.com/v1",
        api_key_env="OPENAI_API_KEY",
    )

    provider = create_provider(entry)

    assert isinstance(provider, OpenAICompatibleModelProvider)


def test_create_provider_rejects_unsupported_provider() -> None:
    entry = ModelConfigEntry(name="claude-3", provider="anthropic")

    with pytest.raises(NotImplementedError, match="Provider 'anthropic' is not implemented"):
        create_provider(entry)
```

- [ ] **Step 2: Run the provider tests to verify they fail first**

Run: `uv run pytest tests/test_cli_providers.py -v`
Expected: FAIL because `cli.providers` does not exist yet.

- [ ] **Step 3: Implement provider dispatch**

```python
# cli/providers.py
import os

from cli.config import ModelConfigEntry
from community.openai_compatible_model_provider import OpenAICompatibleModelProvider
from foundation.model_provider import ModelProvider


def create_provider(entry: ModelConfigEntry) -> ModelProvider:
    if entry.provider == "openai_compatible":
        return OpenAICompatibleModelProvider(
            base_url=entry.base_url,
            api_key=os.environ.get(entry.api_key_env or "", ""),
        )
    if entry.provider == "anthropic":
        raise NotImplementedError("Provider 'anthropic' is not implemented yet")
    raise ValueError(f"Unsupported provider: {entry.provider}")
```

- [ ] **Step 4: Run the provider tests to verify the implementation passes**

Run: `uv run pytest tests/test_cli_providers.py -v`
Expected: PASS with two passing tests.

- [ ] **Step 5: Commit the provider layer**

```bash
git add cli/providers.py tests/test_cli_providers.py
git commit -m "feat: add cli provider selection"
```

### Task 3: Add the minimal REPL loop

**Files:**
- Create: `cli/repl.py`
- Create: `tests/test_cli_repl.py`

- [ ] **Step 1: Write the failing REPL tests**

```python
import asyncio

import pytest

from cli.repl import render_assistant_message, run_repl
from foundation.messages import Message, TextContent


class StubAgent:
    def __init__(self) -> None:
        self.calls: list[str] = []

    async def run(self, text: str) -> Message:
        self.calls.append(text)
        return Message(role="assistant", content=[TextContent(type="text", text=f"reply: {text}")])


def test_render_assistant_message_joins_text_blocks() -> None:
    message = Message(
        role="assistant",
        content=[
            TextContent(type="text", text="hello"),
            TextContent(type="text", text="world"),
        ],
    )

    assert render_assistant_message(message) == "hello\nworld"


@pytest.mark.asyncio
async def test_run_repl_ignores_blank_input_and_exits_on_exit(monkeypatch, capsys) -> None:
    agent = StubAgent()
    inputs = iter(["", "hello", "/exit"])
    monkeypatch.setattr("builtins.input", lambda prompt="": next(inputs))

    await run_repl(agent)

    assert agent.calls == ["hello"]
    assert "reply: hello" in capsys.readouterr().out
```

- [ ] **Step 2: Run the REPL tests to verify they fail before implementation**

Run: `uv run pytest tests/test_cli_repl.py -v`
Expected: FAIL because `cli.repl` does not exist yet.

- [ ] **Step 3: Implement the minimal REPL**

```python
# cli/repl.py
from agent.agent import Agent
from foundation.messages import Message, TextContent


def render_assistant_message(message: Message) -> str:
    parts = [block.text for block in message.content if isinstance(block, TextContent)]
    return "\n".join(parts)


async def run_repl(agent: Agent) -> None:
    while True:
        user_text = input("> ").strip()
        if not user_text:
            continue
        if user_text == "/exit":
            return

        message = await agent.run(user_text)
        output = render_assistant_message(message)
        if output:
            print(output)
```

- [ ] **Step 4: Run the REPL tests to verify the implementation passes**

Run: `uv run pytest tests/test_cli_repl.py -v`
Expected: PASS with two passing tests.

- [ ] **Step 5: Commit the REPL layer**

```bash
git add cli/repl.py tests/test_cli_repl.py
git commit -m "feat: add minimal cli repl"
```

### Task 4: Add interactive startup orchestration

**Files:**
- Create: `cli/interactive.py`
- Modify: `cli/config.py`
- Create: `tests/test_cli_main.py`

- [ ] **Step 1: Write the failing dispatch and interactive tests**

```python
from pathlib import Path

import pytest

from cli.main import main


def test_main_routes_no_args_to_interactive(monkeypatch) -> None:
    seen: list[str] = []

    def fake_run_interactive() -> int:
        seen.append("interactive")
        return 0

    def fake_run_command(argv: list[str]) -> int:
        seen.append(f"command:{argv}")
        return 1

    monkeypatch.setattr("cli.main.run_interactive", fake_run_interactive)
    monkeypatch.setattr("cli.main.run_command", fake_run_command)

    assert main([]) == 0
    assert seen == ["interactive"]


def test_main_routes_args_to_command_mode(monkeypatch) -> None:
    seen: list[str] = []

    def fake_run_interactive() -> int:
        seen.append("interactive")
        return 0

    def fake_run_command(argv: list[str]) -> int:
        seen.append("command")
        assert argv == ["--help"]
        return 3

    monkeypatch.setattr("cli.main.run_interactive", fake_run_interactive)
    monkeypatch.setattr("cli.main.run_command", fake_run_command)

    assert main(["--help"]) == 3
    assert seen == ["command"]
```

- [ ] **Step 2: Run the dispatch tests to verify they fail first**

Run: `uv run pytest tests/test_cli_main.py -v`
Expected: FAIL because `cli.main` does not exist yet.

- [ ] **Step 3: Implement interactive orchestration and CLI dispatch**

```python
# cli/interactive.py
import asyncio
from pathlib import Path

from coding.agents import create_coding_agent
from foundation.model import Model

from .config import load_config, resolve_default_model_entry
from .providers import create_provider
from .repl import run_repl


DEFAULT_CONFIG_PATH = Path("config.json")


def run_interactive(config_path: str | Path = DEFAULT_CONFIG_PATH) -> int:
    config = load_config(config_path)
    entry = resolve_default_model_entry(config)
    provider = create_provider(entry)
    model = Model(entry.name, provider)
    agent = create_coding_agent(model=model, cwd=str(Path.cwd()))
    asyncio.run(run_repl(agent))
    return 0
```

```python
# cli/main.py
from .commands import run_command
from .interactive import run_interactive


def main(argv: list[str] | None = None) -> int:
    args = [] if argv is None else argv
    if args:
        return run_command(args)
    return run_interactive()
```

```python
# cli/__init__.py
from .main import main

__all__ = ["main"]
```

- [ ] **Step 4: Run the dispatch tests to verify the new CLI routing passes**

Run: `uv run pytest tests/test_cli_main.py -v`
Expected: PASS with two passing tests.

- [ ] **Step 5: Commit the interactive dispatch layer**

```bash
git add cli/__init__.py cli/main.py cli/interactive.py tests/test_cli_main.py
git commit -m "feat: add cli startup dispatch"
```

### Task 5: Add the first command-mode skeleton and forward the root entrypoint

**Files:**
- Create: `cli/commands.py`
- Modify: `main.py`
- Modify: `tests/test_cli_main.py`

- [ ] **Step 1: Extend the CLI tests with command behavior and root forwarding expectations**

```python
from cli.commands import run_command


def test_run_command_supports_help(capsys) -> None:
    exit_code = run_command(["--help"])

    captured = capsys.readouterr()
    assert exit_code == 0
    assert "Usage:" in captured.out


def test_run_command_supports_version(capsys) -> None:
    exit_code = run_command(["--version"])

    captured = capsys.readouterr()
    assert exit_code == 0
    assert captured.out.strip() == "baicha 0.1.0"


def test_run_command_supports_placeholder_config(capsys) -> None:
    exit_code = run_command(["config"])

    captured = capsys.readouterr()
    assert exit_code == 0
    assert "not implemented yet" in captured.out
```

- [ ] **Step 2: Run the CLI tests to verify they fail before command implementation**

Run: `uv run pytest tests/test_cli_main.py -v`
Expected: FAIL because `run_command` and root forwarding behavior are not implemented yet.

- [ ] **Step 3: Implement command mode and the root forwarding entrypoint**

```python
# cli/commands.py
VERSION = "baicha 0.1.0"


def run_command(argv: list[str]) -> int:
    if argv == ["--help"]:
        print("Usage: python main.py [--help|--version|config]")
        return 0
    if argv == ["--version"]:
        print(VERSION)
        return 0
    if argv and argv[0] == "config":
        print("config command is not implemented yet")
        return 0

    print(f"Unknown command: {' '.join(argv)}")
    return 1
```

```python
# main.py
from cli.main import main

if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 4: Run the CLI tests to verify help/version/config behavior passes**

Run: `uv run pytest tests/test_cli_main.py -v`
Expected: PASS with all command and dispatch tests green.

- [ ] **Step 5: Commit the command skeleton and forwarding entrypoint**

```bash
git add cli/commands.py main.py tests/test_cli_main.py
git commit -m "feat: add cli command skeleton"
```

### Task 6: Run the startup-focused suite and sync todo 10.1

**Files:**
- Modify: `HELIXENT_REPLICA_TODO.md`

- [ ] **Step 1: Mark the todo 10.1 items complete**

```markdown
- [x] CLI 入口
- [x] 无参数启动进入交互模式
- [x] 带子命令时进入 config/management 模式
- [x] 加载默认模型配置
- [x] provider 选择与初始化
```

- [ ] **Step 2: Run the startup-focused test suite**

Run: `uv run pytest tests/test_cli_config.py tests/test_cli_providers.py tests/test_cli_repl.py tests/test_cli_main.py -v`
Expected: PASS with all startup-focused tests green.

- [ ] **Step 3: Run the broader regression suite around agent startup dependencies**

Run: `uv run pytest tests/test_coding_agent.py tests/test_agent.py tests/test_tools.py -v`
Expected: PASS with all regression tests green.

- [ ] **Step 4: Commit the todo sync**

```bash
git add HELIXENT_REPLICA_TODO.md
git commit -m "chore: mark cli startup milestone complete"
```

- [ ] **Step 5: Capture the final ship state**

Run: `git status --short`
Expected: no unexpected files left modified beyond anything intentionally excluded from the milestone.

---

## Self-Review Checklist

- Spec coverage: startup entrypoint, mode dispatch, minimal config, default-model resolution, provider creation, coding-agent construction, command skeleton, and minimal REPL are all covered by Tasks 1-6.
- Placeholder scan: no `TBD`, `TODO`, or hand-wavy implementation steps remain.
- Type consistency: `CliConfig`, `ModelConfigEntry`, `create_provider`, `run_interactive`, `run_repl`, `run_command`, and `main` use consistent names across all tasks.
