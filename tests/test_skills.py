from pathlib import Path

import pytest

from agent.agent import Agent
from agent.skills.list_skills import list_skills
from agent.skills.skill_reader import SkillFrontmatterError, read_skill_frontmatter
from agent.skills.skills_middleware import create_skills_middleware
from agent.skills.types import SkillDefinition
from foundation.messages import Message, TextContent
from foundation.mock_model_provider import MockModelProvider
from foundation.model import Model


def write_skill_file(path: Path, *, name: str = "demo", description: str = "demo skill") -> None:
    path.write_text(
        "---\n"
        f"name: {name}\n"
        f"description: {description}\n"
        "---\n\n"
        "# Skill\n"
    )


def test_read_skill_frontmatter_reads_name_description_and_path(tmp_path: Path):
    skill_file = tmp_path / "demo" / "SKILL.md"
    skill_file.parent.mkdir()
    write_skill_file(skill_file, name="review", description="Review code changes")

    result = read_skill_frontmatter(str(skill_file))

    assert result == SkillDefinition(
        name="review",
        description="Review code changes",
        path=str(skill_file.resolve()),
    )


def test_read_skill_frontmatter_requires_yaml_frontmatter(tmp_path: Path):
    skill_file = tmp_path / "demo" / "SKILL.md"
    skill_file.parent.mkdir()
    skill_file.write_text("# Missing frontmatter\n")

    with pytest.raises(SkillFrontmatterError, match="requires YAML frontmatter"):
        read_skill_frontmatter(str(skill_file))


def test_read_skill_frontmatter_requires_name_and_description(tmp_path: Path):
    skill_file = tmp_path / "demo" / "SKILL.md"
    skill_file.parent.mkdir()
    skill_file.write_text("---\nname: only-name\n---\n")

    with pytest.raises(SkillFrontmatterError, match="requires string 'description'"):
        read_skill_frontmatter(str(skill_file))


def test_list_skills_discovers_immediate_child_skill_files(tmp_path: Path):
    root = tmp_path / "skills"
    first = root / "review" / "SKILL.md"
    second = root / "plan" / "SKILL.md"
    first.parent.mkdir(parents=True)
    second.parent.mkdir(parents=True)
    write_skill_file(first, name="review", description="Review skill")
    write_skill_file(second, name="plan", description="Plan skill")

    results = list_skills([str(root)])

    assert sorted(results, key=lambda skill: skill.name) == [
        SkillDefinition(name="plan", description="Plan skill", path=str(second.resolve())),
        SkillDefinition(name="review", description="Review skill", path=str(first.resolve())),
    ]


def test_list_skills_supports_multiple_dirs_and_skips_missing(tmp_path: Path):
    first_root = tmp_path / "skills-a"
    second_root = tmp_path / "skills-b"
    first = first_root / "review" / "SKILL.md"
    second = second_root / "plan" / "SKILL.md"
    first.parent.mkdir(parents=True)
    second.parent.mkdir(parents=True)
    write_skill_file(first, name="review", description="Review skill")
    write_skill_file(second, name="plan", description="Plan skill")

    results = list_skills([str(first_root), str(tmp_path / "missing"), str(second_root)])

    assert [skill.name for skill in results] == ["review", "plan"]


def test_list_skills_expands_user_home(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    home = tmp_path / "home"
    monkeypatch.setenv("HOME", str(home))
    skills_root = home / "custom-skills"
    skill_file = skills_root / "review" / "SKILL.md"
    skill_file.parent.mkdir(parents=True)
    write_skill_file(skill_file, name="review", description="Review skill")

    results = list_skills(["~/custom-skills"])

    assert results == [
        SkillDefinition(name="review", description="Review skill", path=str(skill_file.resolve())),
    ]


def test_list_skills_dedupes_by_resolved_path(tmp_path: Path):
    root = tmp_path / "skills"
    alias_root = tmp_path / "skills-alias"
    skill_file = root / "review" / "SKILL.md"
    skill_file.parent.mkdir(parents=True)
    write_skill_file(skill_file, name="review", description="Review skill")
    alias_root.symlink_to(root, target_is_directory=True)

    results = list_skills([str(root), str(alias_root)])

    assert results == [
        SkillDefinition(name="review", description="Review skill", path=str(skill_file.resolve())),
    ]


@pytest.mark.asyncio
async def test_skills_middleware_loads_skills_before_agent_run(tmp_path: Path):
    skills_root = tmp_path / "skills"
    skill_file = skills_root / "review" / "SKILL.md"
    skill_file.parent.mkdir(parents=True)
    write_skill_file(skill_file, name="review", description="Review code changes")

    provider = MockModelProvider(
        responses=[Message(role="assistant", content=[TextContent(type="text", text="done")])]
    )
    agent = Agent(
        model=Model(name="mock_model", provider=provider),
        prompt="base",
        middlewares=[create_skills_middleware([str(skills_root)])],
    )

    await agent.run("start")

    assert agent.messages[-1] == Message(role="assistant", content=[TextContent(type="text", text="done")])
    assert provider.calls[0].prompt.count("<skill_system>") == 1
    assert "review" in provider.calls[0].prompt
    assert str(skill_file.resolve()) in provider.calls[0].prompt


@pytest.mark.asyncio
async def test_skills_middleware_injects_explicit_requested_skill(tmp_path: Path):
    skills_root = tmp_path / "skills"
    review_file = skills_root / "review" / "SKILL.md"
    plan_file = skills_root / "plan" / "SKILL.md"
    review_file.parent.mkdir(parents=True)
    plan_file.parent.mkdir(parents=True)
    write_skill_file(review_file, name="review", description="Review code changes")
    write_skill_file(plan_file, name="plan", description="Plan implementation")

    provider = MockModelProvider(
        responses=[Message(role="assistant", content=[TextContent(type="text", text="done")])]
    )
    agent = Agent(
        model=Model(name="mock_model", provider=provider),
        prompt="base",
        middlewares=[create_skills_middleware([str(skills_root)])],
        requested_skill_name="plan",
    )

    await agent.run("start")

    prompt = provider.calls[0].prompt
    assert "<explicit_skill_invocation>" in prompt
    assert 'The user explicitly selected the skill "plan".' in prompt
    assert str(plan_file.resolve()) in prompt
