from pathlib import Path

from agent.interaction.commands import (
    BUILTIN_COMMANDS,
    BuiltinInvocation,
    PromptSubmission,
    build_prompt_submission,
    filter_commands,
    format_help,
    get_slash_query,
    load_available_commands,
    load_available_commands_from_skills,
    resolve_builtin_command,
)
from agent.skills.types import SkillDefinition
from cli.command_registry import load_available_commands as load_available_commands_via_cli


def write_skill_file(path: Path, *, name: str, description: str) -> None:
    path.write_text(
        "---\n"
        f"name: {name}\n"
        f"description: {description}\n"
        "---\n\n"
        "# Skill\n"
    )


def test_cli_command_registry_reexports_shared_loader() -> None:
    assert load_available_commands_via_cli is load_available_commands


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


def test_load_available_commands_dedupes_skill_names_and_keeps_builtin_on_conflict() -> None:
    skills = [
        SkillDefinition(name="help", description="Conflicting help skill", path="/tmp/help/SKILL.md"),
        SkillDefinition(name="review", description="Review code changes", path="/tmp/review/SKILL.md"),
        SkillDefinition(name="REVIEW", description="Duplicate review skill", path="/tmp/review-2/SKILL.md"),
    ]

    commands = load_available_commands_from_skills(skills)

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
    assert resolve_builtin_command("/help") == BuiltinInvocation(name="help", args="")
    assert resolve_builtin_command("/help review") == BuiltinInvocation(name="help", args="review")
    assert resolve_builtin_command("  /help review  ") == BuiltinInvocation(name="help", args="review")
    assert resolve_builtin_command("/clear") == BuiltinInvocation(name="clear", args="")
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


def test_format_help_omits_skills_section_when_no_skills_exist() -> None:
    help_text = format_help(BUILTIN_COMMANDS)

    assert "_Built-in_" in help_text
    assert "_Skills_" not in help_text


def test_build_prompt_submission_sets_requested_skill_only_for_skill_commands(tmp_path: Path) -> None:
    skills_root = tmp_path / "skills"
    review_file = skills_root / "review" / "SKILL.md"
    review_file.parent.mkdir(parents=True)
    write_skill_file(review_file, name="review", description="Review code changes")

    commands = load_available_commands([str(skills_root)])

    assert build_prompt_submission("hello", commands) == PromptSubmission(
        text="hello",
        requested_skill_name=None,
    )
    assert build_prompt_submission("/help", commands) == PromptSubmission(
        text="/help",
        requested_skill_name=None,
    )
    assert build_prompt_submission("/review check this diff", commands) == PromptSubmission(
        text="/review check this diff",
        requested_skill_name="review",
    )
