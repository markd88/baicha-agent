# Slash Command Registry Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a registry-backed slash-command system to the interactive TUI so `/help`, `/clear`, `/exit`, skill-backed commands, and command matching/filtering all work through one consistent path.

**Architecture:** Introduce a focused `cli/command_registry.py` module that owns built-in command definitions, skill conversion, normalization, help formatting, and prompt submission logic. Refactor `cli/tui.py` to depend on that registry instead of hard-coding command behavior, and update `cli/interactive.py` to load command metadata once at startup and inject it into the TUI session.

**Tech Stack:** Python 3.13, `dataclasses`, `typing`, existing `agent.skills.list_skills`, existing `coding.agents.create_coding_agent`, existing TUI/session code in `cli/tui.py`, `pytest`.

---

## File Structure

### New files

- `cli/command_registry.py` — slash-command types, built-in definitions, skill loading, normalization, filtering, help formatting, and prompt submission helpers.
- `tests/test_cli_command_registry.py` — tests for registry behavior, built-in parsing, skill conversion, filtering, and help text.

### Modified files

- `cli/tui.py` — stop hard-coding slash commands; accept injected commands, use the registry for built-in execution and skill routing, and emit unknown-command/help transcript messages.
- `cli/interactive.py` — load available commands at startup and pass them into `TuiSession`.
- `tests/test_cli_tui.py` — update TUI tests to cover registry-backed built-ins, unknown commands, and skill-backed routing.
- `tests/test_cli_interactive.py` — verify startup injects commands into `TuiSession`.
- `cli/__init__.py` — export registry helpers if you want the CLI package surface to stay convenient.
- `HELIXENT_REPLICA_TODO.md` — mark todo 10.3 complete after verification passes.

---

### Task 1: Add the slash-command registry module

**Files:**
- Create: `cli/command_registry.py`
- Create: `tests/test_cli_command_registry.py`

- [ ] **Step 1: Write the failing registry tests**

```python
from pathlib import Path

from agent.skills.types import SkillDefinition
from cli.command_registry import (
    BUILTIN_COMMANDS,
    build_prompt_submission,
    filter_commands,
    format_help,
    get_slash_query,
    load_available_commands,
    resolve_builtin_command,
)


def write_skill_file(path: Path, *, name: str, description: str) -> None:
    path.write_text(
        "---\n"
        f"name: {name}\n"
        f"description: {description}\n"
        "---\n\n"
        "# Skill\n"
    )


def test_builtin_commands_define_help_clear_exit() -> None:
    assert [command.name for command in BUILTIN_COMMANDS] == ["clear", "exit", "help"]
    assert [command.type for command in BUILTIN_COMMANDS] == ["builtin", "builtin", "builtin"]


def test_load_available_commands_merges_builtins_and_skills(tmp_path: Path) -> None:
    skills_root = tmp_path / "skills"
    review_file = skills_root / "review" / "SKILL.md"
    plan_file = skills_root / "plan" / "SKILL.md"
    review_file.parent.mkdir(parents=True)
    plan_file.parent.mkdir(parents=True)
    write_skill_file(review_file, name="review", description="Review code changes")
    write_skill_file(plan_file, name="plan", description="Plan implementation")

    commands = load_available_commands([str(skills_root)])

    assert [(command.name, command.type) for command in commands] == [
        ("clear", "builtin"),
        ("exit", "builtin"),
        ("help", "builtin"),
        ("plan", "skill"),
        ("review", "skill"),
    ]


def test_load_available_commands_dedupes_skill_names_and_keeps_builtin_on_conflict(tmp_path: Path) -> None:
    skills_root = tmp_path / "skills"
    help_file = skills_root / "help" / "SKILL.md"
    review_file = skills_root / "review" / "SKILL.md"
    alias_file = skills_root / "Review" / "SKILL.md"
    help_file.parent.mkdir(parents=True)
    review_file.parent.mkdir(parents=True)
    alias_file.parent.mkdir(parents=True)
    write_skill_file(help_file, name="help", description="Conflicting help skill")
    write_skill_file(review_file, name="review", description="Review code changes")
    write_skill_file(alias_file, name="REVIEW", description="Duplicate review skill")

    commands = load_available_commands([str(skills_root)])

    assert [(command.name, command.type) for command in commands] == [
        ("clear", "builtin"),
        ("exit", "builtin"),
        ("help", "builtin"),
        ("review", "skill"),
    ]


def test_filter_commands_prefers_name_prefix_then_name_then_description() -> None:
    commands = [
        SkillDefinition(name="review", description="Check a diff", path="/tmp/review/SKILL.md"),
        SkillDefinition(name="code-review", description="Review code changes", path="/tmp/code-review/SKILL.md"),
        SkillDefinition(name="plan", description="Review the implementation plan", path="/tmp/plan/SKILL.md"),
    ]
    loaded = load_available_commands_from_skills(commands)

    filtered = filter_commands(loaded, "rev")

    assert [command.name for command in filtered] == ["review", "code-review", "plan"]


def test_get_slash_query_only_returns_single_token_queries() -> None:
    assert get_slash_query("/he") == "he"
    assert get_slash_query("/help") == "help"
    assert get_slash_query("/help more") is None
    assert get_slash_query("hello") is None


def test_resolve_builtin_command_parses_optional_args() -> None:
    assert resolve_builtin_command("/help") == {"name": "help", "args": ""}
    assert resolve_builtin_command("/help review") == {"name": "help", "args": "review"}
    assert resolve_builtin_command("/clear") == {"name": "clear", "args": ""}
    assert resolve_builtin_command("/review") is None


def test_format_help_lists_builtins_and_skills_separately(tmp_path: Path) -> None:
    skills_root = tmp_path / "skills"
    review_file = skills_root / "review" / "SKILL.md"
    review_file.parent.mkdir(parents=True)
    write_skill_file(review_file, name="review", description="Review code changes")

    commands = load_available_commands([str(skills_root)])
    help_text = format_help(commands)

    assert "**Available slash commands**" in help_text
    assert "_Built-in_" in help_text
    assert "`/help` — List available slash commands" in help_text
    assert "_Skills_" in help_text
    assert "`/review` — Review code changes" in help_text


def test_format_help_shows_detail_for_specific_command(tmp_path: Path) -> None:
    skills_root = tmp_path / "skills"
    review_file = skills_root / "review" / "SKILL.md"
    review_file.parent.mkdir(parents=True)
    write_skill_file(review_file, name="review", description="Review code changes")

    commands = load_available_commands([str(skills_root)])

    assert "**/review**" in format_help(commands, "review")
    assert "Unknown command" in format_help(commands, "missing")


def test_build_prompt_submission_sets_requested_skill_only_for_skill_commands(tmp_path: Path) -> None:
    skills_root = tmp_path / "skills"
    review_file = skills_root / "review" / "SKILL.md"
    review_file.parent.mkdir(parents=True)
    write_skill_file(review_file, name="review", description="Review code changes")

    commands = load_available_commands([str(skills_root)])

    assert build_prompt_submission("hello", commands) == {
        "text": "hello",
        "requested_skill_name": None,
    }
    assert build_prompt_submission("/help", commands) == {
        "text": "/help",
        "requested_skill_name": None,
    }
    assert build_prompt_submission("/review check this diff", commands) == {
        "text": "/review check this diff",
        "requested_skill_name": "review",
    }
```

- [ ] **Step 2: Run the registry tests to verify they fail before implementation**

Run: `pytest tests/test_cli_command_registry.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'cli.command_registry'`.

- [ ] **Step 3: Implement the registry module**

```python
# cli/command_registry.py
from dataclasses import dataclass
from typing import Literal

from agent.skills.list_skills import list_skills
from agent.skills.types import SkillDefinition


@dataclass(frozen=True)
class SlashCommand:
    name: str
    description: str
    type: Literal["builtin", "skill"]


@dataclass(frozen=True)
class BuiltinInvocation:
    name: str
    args: str


@dataclass(frozen=True)
class PromptSubmission:
    text: str
    requested_skill_name: str | None


BUILTIN_COMMANDS = [
    SlashCommand(
        name="clear",
        description="Clear the current conversation history",
        type="builtin",
    ),
    SlashCommand(
        name="exit",
        description="Exit the TUI session",
        type="builtin",
    ),
    SlashCommand(
        name="help",
        description="List available slash commands, or show details for one (`/help <name>`)",
        type="builtin",
    ),
]


def load_available_commands(skills_dirs: list[str] | None = None) -> list[SlashCommand]:
    return load_available_commands_from_skills(list_skills(skills_dirs))


def load_available_commands_from_skills(skills: list[SkillDefinition]) -> list[SlashCommand]:
    skill_commands = [
        SlashCommand(name=skill.name, description=skill.description, type="skill")
        for skill in skills
    ]
    return _dedupe_commands([*BUILTIN_COMMANDS, *sorted(skill_commands, key=lambda command: command.name.lower())])


def filter_commands(commands: list[SlashCommand], filter_text: str) -> list[SlashCommand]:
    normalized = _normalize_name(filter_text)
    if not normalized:
        return commands

    return sorted(
        [command for command in commands if _matches_filter(command, normalized)],
        key=lambda command: (-_match_score(command, normalized), command.name.lower()),
    )


def get_slash_query(text: str) -> str | None:
    if not text.startswith("/"):
        return None
    if any(character.isspace() for character in text):
        return None
    return _normalize_name(text)


def resolve_builtin_command(text: str) -> dict[str, str] | None:
    trimmed = text.strip()
    if not trimmed:
        return None

    parts = trimmed.split(maxsplit=1)
    token = _normalize_name(parts[0])
    args = parts[1] if len(parts) == 2 else ""
    builtin = next((command for command in BUILTIN_COMMANDS if command.name == token), None)
    if builtin is None:
        return None
    return {"name": builtin.name, "args": args.strip()}


def format_help(commands: list[SlashCommand], target: str | None = None) -> str:
    if target:
        normalized_target = _normalize_name(target)
        match = next((command for command in commands if command.name.lower() == normalized_target), None)
        if match is None:
            return f"Unknown command: `/{target}`. Run `/help` to see available commands."
        kind = "Built-in command" if match.type == "builtin" else "Skill"
        return f"**/{match.name}** — _{kind}_\n\n{match.description}"

    builtins = [command for command in commands if command.type == "builtin"]
    skills = [command for command in commands if command.type == "skill"]
    lines = ["**Available slash commands**", "", "_Built-in_"]
    for command in builtins:
        lines.append(f"- `/{command.name}` — {command.description}")
    if skills:
        lines.extend(["", "_Skills_"])
        for command in skills:
            lines.append(f"- `/{command.name}` — {command.description}")
    lines.extend(["", "Run `/help <name>` for details on a single command."])
    return "\n".join(lines)


def build_prompt_submission(text: str, commands: list[SlashCommand]) -> dict[str, str | None]:
    stripped = text.strip()
    if not stripped.startswith("/"):
        return {"text": text, "requested_skill_name": None}

    token = stripped.split(maxsplit=1)[0]
    normalized_token = _normalize_name(token)
    match = next(
        (
            command
            for command in commands
            if command.type == "skill" and command.name.lower() == normalized_token
        ),
        None,
    )
    return {
        "text": text,
        "requested_skill_name": None if match is None else match.name,
    }


def _dedupe_commands(commands: list[SlashCommand]) -> list[SlashCommand]:
    deduped: list[SlashCommand] = []
    seen: set[str] = set()
    for command in commands:
        normalized = command.name.lower()
        if normalized in seen:
            continue
        seen.add(normalized)
        deduped.append(command)
    return deduped


def _normalize_name(value: str) -> str:
    return value.removeprefix("/").strip().lower()


def _matches_filter(command: SlashCommand, normalized_filter: str) -> bool:
    return normalized_filter in command.name.lower() or normalized_filter in command.description.lower()


def _match_score(command: SlashCommand, normalized_filter: str) -> int:
    name = command.name.lower()
    description = command.description.lower()
    if name.startswith(normalized_filter):
        return 3
    if normalized_filter in name:
        return 2
    if normalized_filter in description:
        return 1
    return 0
```

- [ ] **Step 4: Fix the registry test helper import if needed**

If `tests/test_cli_command_registry.py` cannot call `load_available_commands_from_skills`, add this import at the top of the file:

```python
from cli.command_registry import load_available_commands_from_skills
```

And keep the existing import block as:

```python
from cli.command_registry import (
    BUILTIN_COMMANDS,
    build_prompt_submission,
    filter_commands,
    format_help,
    get_slash_query,
    load_available_commands,
    load_available_commands_from_skills,
    resolve_builtin_command,
)
```

- [ ] **Step 5: Run the registry tests to verify the implementation passes**

Run: `pytest tests/test_cli_command_registry.py -v`
Expected: PASS with nine passing tests.

- [ ] **Step 6: Commit the registry module**

```bash
git add cli/command_registry.py tests/test_cli_command_registry.py
git commit -m "feat: add slash command registry"
```

---

### Task 2: Refactor the TUI to use the registry for built-ins and skill routing

**Files:**
- Modify: `cli/tui.py`
- Modify: `tests/test_cli_tui.py`

- [ ] **Step 1: Write the failing TUI tests for registry-backed command behavior**

Add these tests to `tests/test_cli_tui.py`:

```python
from cli.command_registry import SlashCommand


class RoutedStubAgent:
    def __init__(self, events):
        self._events = events
        self.calls: list[dict[str, str | None]] = []

    async def events(self, text: str):
        self.calls.append(
            {
                "text": text,
                "requested_skill_name": getattr(self, "requested_skill_name", None),
            }
        )
        for event in self._events:
            yield event


@pytest.mark.asyncio
async def test_tui_session_help_command_uses_registry_help_text(capsys) -> None:
    commands = [
        SlashCommand(name="clear", description="Clear the current conversation history", type="builtin"),
        SlashCommand(name="exit", description="Exit the TUI session", type="builtin"),
        SlashCommand(name="help", description="List available slash commands, or show details for one (`/help <name>`)", type="builtin"),
        SlashCommand(name="review", description="Review code changes", type="skill"),
    ]
    inputs = iter(["/help", "/exit"])
    session = TuiSession(agent=StubAgent([]), commands=commands, input_func=lambda prompt="": next(inputs))

    await session.run()

    output = capsys.readouterr().out
    assert "**Available slash commands**" in output
    assert "`/review` — Review code changes" in output


@pytest.mark.asyncio
async def test_tui_session_help_detail_command_renders_single_command_help(capsys) -> None:
    commands = [
        SlashCommand(name="clear", description="Clear the current conversation history", type="builtin"),
        SlashCommand(name="exit", description="Exit the TUI session", type="builtin"),
        SlashCommand(name="help", description="List available slash commands, or show details for one (`/help <name>`)", type="builtin"),
        SlashCommand(name="review", description="Review code changes", type="skill"),
    ]
    inputs = iter(["/help review", "/exit"])
    session = TuiSession(agent=StubAgent([]), commands=commands, input_func=lambda prompt="": next(inputs))

    await session.run()

    output = capsys.readouterr().out
    assert "**/review**" in output
    assert "Review code changes" in output


@pytest.mark.asyncio
async def test_tui_session_unknown_slash_command_does_not_call_agent(capsys) -> None:
    commands = [
        SlashCommand(name="clear", description="Clear the current conversation history", type="builtin"),
        SlashCommand(name="exit", description="Exit the TUI session", type="builtin"),
        SlashCommand(name="help", description="List available slash commands, or show details for one (`/help <name>`)", type="builtin"),
    ]
    agent = RoutedStubAgent([])
    inputs = iter(["/unknown", "/exit"])
    session = TuiSession(agent=agent, commands=commands, input_func=lambda prompt="": next(inputs))

    await session.run()

    output = capsys.readouterr().out
    assert agent.calls == []
    assert "Unknown command" in output


@pytest.mark.asyncio
async def test_tui_session_skill_command_sets_requested_skill_name_before_submission() -> None:
    commands = [
        SlashCommand(name="clear", description="Clear the current conversation history", type="builtin"),
        SlashCommand(name="exit", description="Exit the TUI session", type="builtin"),
        SlashCommand(name="help", description="List available slash commands, or show details for one (`/help <name>`)", type="builtin"),
        SlashCommand(name="review", description="Review code changes", type="skill"),
    ]
    agent = RoutedStubAgent(
        [
            AgentMessageEvent(
                type="message",
                message=Message(
                    role="assistant",
                    content=[TextContent(type="text", text="reviewed")],
                ),
            )
        ]
    )
    inputs = iter(["/review check this diff", "/exit"])
    session = TuiSession(agent=agent, commands=commands, input_func=lambda prompt="": next(inputs))

    await session.run()

    assert agent.calls == [
        {
            "text": "/review check this diff",
            "requested_skill_name": "review",
        }
    ]
```

- [ ] **Step 2: Run the TUI tests to verify they fail before refactor**

Run: `pytest tests/test_cli_tui.py -v`
Expected: FAIL because `TuiSession.__init__()` does not accept `commands` and slash-command routing is still hard-coded.

- [ ] **Step 3: Refactor `cli/tui.py` to use the registry helpers**

Make these imports at the top of `cli/tui.py`:

```python
import asyncio
import sys
from collections.abc import Callable

from agent.agent import Agent
from coding.permissions import ApprovalDecision, ApprovalManager
from foundation.messages import ToolUseContent
from foundation.tools import ToolInput

from .command_registry import (
    PromptSubmission,
    SlashCommand,
    build_prompt_submission,
    format_help,
    resolve_builtin_command,
)
from .tui_state import (
    AskUserPromptState,
    TranscriptEntry,
    TuiState,
    apply_agent_event,
    clear_transcript,
    set_approval_request,
    set_ask_user_prompt,
)
```

Update the session constructor and state setup to accept commands:

```python
class TuiSession:
    def __init__(
        self,
        agent: Agent | None,
        commands: list[SlashCommand] | None = None,
        input_func: Callable[[str], str] | None = None,
    ):
        self.agent = agent
        self.commands = commands or []
        self.state = TuiState()
        self._approval_manager = ApprovalManager()
        self._ask_user_future: asyncio.Future[ToolInput] | None = None
        self._has_rendered = False
        self._input = input if input_func is None else input_func

        self._approval_manager.subscribe(self._on_approval_request)
```

Replace the top of the input loop inside `run()` with registry-backed dispatch:

```python
        while True:
            self.render()
            user_text = self._input(self._input_prompt()).strip()
            if not user_text:
                continue

            builtin = resolve_builtin_command(user_text)
            if builtin is not None:
                if self._handle_builtin_command(builtin["name"], builtin["args"]):
                    return
                continue

            if user_text.startswith("/"):
                submission = build_prompt_submission(user_text, self.commands)
                if submission["requested_skill_name"] is None:
                    self.state.transcript.append(
                        self._system_entry(
                            f"Unknown command: `{user_text.split(maxsplit=1)[0]}`. Run `/help` to see available commands."
                        )
                    )
                    continue
                await self._run_agent_turn(submission)
                continue
```

Keep prompt handling for approval and ask-user-question before normal prompt submission by moving those branches above the slash-command logic:

```python
            if self.state.approval_prompt is not None:
                if self._handle_approval_input(user_text):
                    continue
                continue
            if self.state.ask_user_prompt is not None:
                if self._handle_question_input(user_text):
                    continue
                continue
```

Add a helper for the actual agent run near the bottom of the class:

```python
    async def _run_agent_turn(self, submission: PromptSubmission) -> None:
        if self.agent is None:
            raise RuntimeError("TUI session requires an agent before running")

        previous_requested_skill_name = self.agent.requested_skill_name
        self.agent.requested_skill_name = submission.requested_skill_name
        try:
            async for event in self.agent.events(submission.text):
                apply_agent_event(self.state, event)
                self.render()
        finally:
            self.agent.requested_skill_name = previous_requested_skill_name
```

Replace `_handle_builtin_command()` with registry-aware behavior:

```python
    def _handle_builtin_command(self, name: str, args: str) -> bool:
        if name == "exit":
            return True
        if name == "clear":
            clear_transcript(self.state)
            return False
        if name == "help":
            target = args or None
            self.state.transcript.append(
                self._system_entry(format_help(self.commands, target))
            )
            return False
        return False
```

Replace the static command hint line in `render()` with a dynamic one:

```python
        command_names = [f"/{command.name}" for command in self.commands if command.type == "builtin"]
        hint_line = " ".join(command_names[:3]) if command_names else "/help /clear /exit"
        lines.append(f"[commands] {hint_line}")
```

And replace the old normal-prompt agent call with the helper:

```python
            await self._run_agent_turn(PromptSubmission(text=user_text, requested_skill_name=None))
```

- [ ] **Step 4: Update the existing `/help` and `/clear` test to construct commands explicitly**

Replace the `test_tui_session_help_and_clear_commands` session setup with:

```python
    commands = [
        SlashCommand(name="clear", description="Clear the current conversation history", type="builtin"),
        SlashCommand(name="exit", description="Exit the TUI session", type="builtin"),
        SlashCommand(name="help", description="List available slash commands, or show details for one (`/help <name>`)", type="builtin"),
    ]
    inputs = iter(["/help", "/clear", "/exit"])
    session = TuiSession(agent=StubAgent([]), commands=commands, input_func=lambda prompt="": next(inputs))
```

Keep the assertions but change the help-output assertion to:

```python
    assert "**Available slash commands**" in output
```

- [ ] **Step 5: Run the TUI tests to verify the refactor passes**

Run: `pytest tests/test_cli_tui.py -v`
Expected: PASS with ten passing tests.

- [ ] **Step 6: Commit the TUI routing refactor**

```bash
git add cli/tui.py tests/test_cli_tui.py
git commit -m "feat: route tui slash commands through registry"
```

---

### Task 3: Inject slash commands during interactive startup

**Files:**
- Modify: `cli/interactive.py`
- Modify: `tests/test_cli_interactive.py`
- Modify: `cli/__init__.py`

- [ ] **Step 1: Write the failing interactive startup test**

Replace the `StubSession` constructor and assertions in `tests/test_cli_interactive.py` with this version:

```python
    monkeypatch.setattr("cli.interactive.create_provider", lambda entry: object())
    monkeypatch.setattr("cli.interactive.load_available_commands", lambda skills_dirs: ["help", "review"])

    class StubSession:
        def __init__(self, agent=None, commands=None):
            self.agent = agent
            self.commands = commands
            self.ask_user_question = object()
            self.ask_tool_approval = object()
            created["session"] = self
```

And add this assertion near the bottom:

```python
    assert created["session"].commands == ["help", "review"]
```

- [ ] **Step 2: Run the interactive startup test to verify it fails first**

Run: `pytest tests/test_cli_interactive.py -v`
Expected: FAIL because `load_available_commands` is not imported or `TuiSession` is not receiving `commands`.

- [ ] **Step 3: Load commands at startup and pass them into the session**

Update the imports at the top of `cli/interactive.py`:

```python
import asyncio
from pathlib import Path

from coding.agents import create_coding_agent
from foundation.model import Model

from .command_registry import load_available_commands
from .config import load_config, resolve_default_model_entry
from .env import load_env_file
from .providers import create_provider
from .tui import TuiSession
```

Then update `run_interactive()` to build commands and pass them into the session:

```python
def run_interactive(config_path: str | Path = DEFAULT_CONFIG_PATH) -> int:
    load_env_file()
    config = load_config(config_path)
    entry = resolve_default_model_entry(config)
    provider = create_provider(entry)
    model = Model(name=entry.name, provider=provider)
    skills_dirs = [str(Path.cwd() / ".agents" / "skills")]
    session = TuiSession(agent=None, commands=load_available_commands(skills_dirs))  # type: ignore[arg-type]
    agent = create_coding_agent(
        model=model,
        cwd=str(Path.cwd()),
        skills_dirs=skills_dirs,
        ask_user_question=session.ask_user_question,
        ask_tool_approval=session.ask_tool_approval,
    )
    session.agent = agent
    asyncio.run(session.run())
    return 0
```

Update `cli/__init__.py` to export the registry helpers you want available at package level:

```python
from .command_registry import (
    BUILTIN_COMMANDS,
    build_prompt_submission,
    filter_commands,
    format_help,
    get_slash_query,
    load_available_commands,
    resolve_builtin_command,
)
```

And extend `__all__` with:

```python
    "BUILTIN_COMMANDS",
    "build_prompt_submission",
    "filter_commands",
    "format_help",
    "get_slash_query",
    "load_available_commands",
    "resolve_builtin_command",
```

- [ ] **Step 4: Run the interactive startup test to verify it passes**

Run: `pytest tests/test_cli_interactive.py -v`
Expected: PASS with one passing test.

- [ ] **Step 5: Commit the startup injection change**

```bash
git add cli/interactive.py cli/__init__.py tests/test_cli_interactive.py
git commit -m "feat: load slash commands at interactive startup"
```

---

### Task 4: Verify the full slash-command milestone and update the todo list

**Files:**
- Modify: `HELIXENT_REPLICA_TODO.md`

- [ ] **Step 1: Mark todo 10.3 complete**

Change this block in `HELIXENT_REPLICA_TODO.md`:

```markdown
### 10.3 Slash Commands
- [ ] `/help`
- [ ] `/clear`
- [ ] `/exit`
- [ ] skills 转 command
- [ ] command 过滤和匹配
```

To:

```markdown
### 10.3 Slash Commands
- [x] `/help`
- [x] `/clear`
- [x] `/exit`
- [x] skills 转 command
- [x] command 过滤和匹配
```

- [ ] **Step 2: Run the targeted CLI tests**

Run: `pytest tests/test_cli_command_registry.py tests/test_cli_tui.py tests/test_cli_interactive.py tests/test_skills.py tests/test_coding_agent.py -v`
Expected: PASS with all tests green.

- [ ] **Step 3: Run the full CLI regression suite**

Run: `pytest tests/test_cli_config.py tests/test_cli_env.py tests/test_cli_interactive.py tests/test_cli_main.py tests/test_cli_providers.py tests/test_cli_repl.py tests/test_cli_tui.py tests/test_cli_tui_state.py tests/test_cli_command_registry.py -v`
Expected: PASS with all CLI tests green.

- [ ] **Step 4: Commit the completed milestone**

```bash
git add HELIXENT_REPLICA_TODO.md
git commit -m "chore: mark slash command milestone complete"
```

---

## Self-Review

### Spec coverage

Covered in the tasks above:

- unified registry for built-ins and skills — Task 1
- parsing `/name` before agent submission — Task 2
- built-in `/help`, `/clear`, `/exit` — Task 2
- skill-to-command conversion — Task 1 and Task 3
- normalized matching and deduplication — Task 1
- filtering helpers — Task 1
- TUI routing tests — Task 2 and Task 4
- startup injection in interactive mode — Task 3

No spec gaps remain.

### Placeholder scan

Checked for forbidden placeholders:

- no `TBD`
- no `TODO`
- no “implement later”
- each code-changing step includes concrete code
- each verification step includes an exact command and expected result

### Type consistency

The plan uses one consistent set of names throughout:

- `SlashCommand`
- `BuiltinInvocation`
- `PromptSubmission`
- `load_available_commands()`
- `filter_commands()`
- `resolve_builtin_command()`
- `format_help()`
- `build_prompt_submission()`
- `get_slash_query()`

The TUI consistently routes through `requested_skill_name` instead of introducing a second skill-routing mechanism.
