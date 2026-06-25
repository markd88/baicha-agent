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
    skill_commands = sorted(
        (
            SlashCommand(name=skill.name, description=skill.description, type="skill")
            for skill in skills
        ),
        key=lambda command: _normalize_name(command.name),
    )
    return _dedupe_commands([*BUILTIN_COMMANDS, *skill_commands])


def filter_commands(commands: list[SlashCommand], filter_text: str) -> list[SlashCommand]:
    normalized = _normalize_name(filter_text)
    if not normalized:
        return commands

    scored_matches = [
        (_match_score(command, normalized), command)
        for command in commands
    ]
    filtered = [
        (score, command)
        for score, command in scored_matches
        if score > 0
    ]
    return [
        command
        for _, command in sorted(
            filtered,
            key=lambda item: (-item[0], _normalize_name(item[1].name)),
        )
    ]


def get_slash_query(text: str) -> str | None:
    if not text.startswith("/"):
        return None
    if any(character.isspace() for character in text):
        return None
    normalized = _normalize_name(text)
    return normalized or None


def resolve_builtin_command(text: str) -> BuiltinInvocation | None:
    trimmed = text.strip()
    if not trimmed:
        return None

    parts = trimmed.split(maxsplit=1)
    token = _normalize_name(parts[0])
    args = parts[1].strip() if len(parts) == 2 else ""
    builtin = next((command for command in BUILTIN_COMMANDS if command.name == token), None)
    if builtin is None:
        return None

    return BuiltinInvocation(name=builtin.name, args=args)


def format_help(commands: list[SlashCommand], target: str | None = None) -> str:
    if target:
        normalized_target = _normalize_name(target)
        match = next(
            (command for command in commands if _normalize_name(command.name) == normalized_target),
            None,
        )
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


def build_prompt_submission(text: str, commands: list[SlashCommand]) -> PromptSubmission:
    stripped = text.strip()
    if not stripped.startswith("/"):
        return PromptSubmission(text=text, requested_skill_name=None)

    token = stripped.split(maxsplit=1)[0]
    normalized_token = _normalize_name(token)
    match = next(
        (
            command
            for command in commands
            if command.type == "skill" and _normalize_name(command.name) == normalized_token
        ),
        None,
    )
    return PromptSubmission(
        text=text,
        requested_skill_name=None if match is None else match.name,
    )


def _dedupe_commands(commands: list[SlashCommand]) -> list[SlashCommand]:
    deduped: list[SlashCommand] = []
    seen: set[str] = set()
    for command in commands:
        normalized = _normalize_name(command.name)
        if normalized in seen:
            continue
        seen.add(normalized)
        deduped.append(command)
    return deduped


def _normalize_name(value: str) -> str:
    return value.removeprefix("/").strip().lower()


def _match_score(command: SlashCommand, normalized_filter: str) -> int:
    name = _normalize_name(command.name)
    description = command.description.lower()
    if name.startswith(normalized_filter):
        return 3
    if normalized_filter in name:
        return 2
    if normalized_filter in description:
        return 1
    return 0
