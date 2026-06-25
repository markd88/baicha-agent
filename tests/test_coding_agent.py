from pathlib import Path

import pytest

from agent.agent import Agent
from coding.agents import create_baicha_code_agent, create_coding_agent
from coding.permissions import FileApprovalPersistence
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


def build_model(provider: MockModelProvider | None = None) -> Model:
    return Model(name="mock_model", provider=provider or MockModelProvider())


def test_create_baicha_code_agent_assembles_default_tools_and_middlewares(tmp_path: Path):
    agent = create_baicha_code_agent(
        model=build_model(),
        cwd=str(tmp_path),
        requested_skill_name="review",
    )

    assert isinstance(agent, Agent)
    assert [tool.name for tool in agent.tools] == [
        "bash",
        "file_info",
        "list_files",
        "glob_search",
        "grep_search",
        "mkdir",
        "move_path",
        "read_file",
        "write_file",
        "str_replace",
        "apply_patch",
        "todo_write",
    ]
    assert len(agent.middlewares) == 2
    assert agent.requested_skill_name == "review"


def test_create_coding_agent_remains_a_compatibility_alias(tmp_path: Path):
    primary = create_baicha_code_agent(model=build_model(), cwd=str(tmp_path))
    alias = create_coding_agent(model=build_model(), cwd=str(tmp_path))

    assert [tool.name for tool in primary.tools] == [tool.name for tool in alias.tools]
    assert len(primary.middlewares) == len(alias.middlewares)


def test_create_coding_agent_adds_ask_user_question_only_when_callback_is_present(tmp_path: Path):
    async def ask_callback(params: dict[str, object]) -> dict[str, object]:
        return {"answers": [{"question_index": 0, "selected_labels": ["A"]}]}

    default_agent = create_coding_agent(model=build_model(), cwd=str(tmp_path))
    asking_agent = create_coding_agent(
        model=build_model(),
        cwd=str(tmp_path),
        ask_user_question=ask_callback,
    )

    assert "ask_user_question" not in [tool.name for tool in default_agent.tools]
    assert "ask_user_question" in [tool.name for tool in asking_agent.tools]


def test_create_coding_agent_adds_approval_middleware_only_when_callback_is_present(tmp_path: Path):
    async def ask_approval(tool_use):
        return "allow_once"

    default_agent = create_coding_agent(model=build_model(), cwd=str(tmp_path))
    guarded_agent = create_coding_agent(
        model=build_model(),
        cwd=str(tmp_path),
        ask_tool_approval=ask_approval,
    )

    assert len(default_agent.middlewares) == 2
    assert len(guarded_agent.middlewares) == 3


def test_create_coding_agent_accepts_custom_approval_persistence(tmp_path: Path):
    async def ask_approval(tool_use):
        return "allow_once"

    persistence = FileApprovalPersistence(file_name=".custom_permissions.json")
    agent = create_coding_agent(
        model=build_model(),
        cwd=str(tmp_path),
        ask_tool_approval=ask_approval,
        approval_persistence=persistence,
    )

    assert len(agent.middlewares) == 3


def test_create_coding_agent_preloads_agents_markdown_when_present(tmp_path: Path):
    (tmp_path / "AGENTS.md").write_text("Follow repository instructions.")

    agent = create_coding_agent(model=build_model(), cwd=str(tmp_path))

    assert len(agent.messages) == 1
    assert agent.messages[0].role == "user"
    first_block = agent.messages[0].content[0]
    assert isinstance(first_block, TextContent)
    assert "AGENTS.md" in first_block.text
    assert "Follow repository instructions." in first_block.text


def test_create_coding_agent_skips_agents_preload_when_file_is_absent(tmp_path: Path):
    agent = create_coding_agent(model=build_model(), cwd=str(tmp_path))

    assert agent.messages == []


@pytest.mark.asyncio
async def test_create_coding_agent_defaults_skills_dir_from_cwd_and_injects_requested_skill(tmp_path: Path):
    skill_file = tmp_path / ".agents" / "skills" / "review" / "SKILL.md"
    skill_file.parent.mkdir(parents=True)
    write_skill_file(skill_file, name="review", description="Review code changes")

    provider = MockModelProvider(
        responses=[Message(role="assistant", content=[TextContent(type="text", text="done")])]
    )
    agent = create_coding_agent(
        model=build_model(provider),
        cwd=str(tmp_path),
        requested_skill_name="review",
    )

    result = await agent.run("start")

    assert result == Message(role="assistant", content=[TextContent(type="text", text="done")])
    prompt = provider.calls[0].prompt
    assert "<working_directory dir=\"" in prompt
    assert "<skill_system>" in prompt
    assert "<explicit_skill_invocation>" in prompt
    assert str(skill_file.resolve()) in prompt


@pytest.mark.asyncio
async def test_create_coding_agent_preserves_agents_preload_in_model_messages(tmp_path: Path):
    (tmp_path / "AGENTS.md").write_text("Repo policy")
    skill_file = tmp_path / ".agents" / "skills" / "review" / "SKILL.md"
    skill_file.parent.mkdir(parents=True)
    write_skill_file(skill_file, name="review", description="Review code changes")

    provider = MockModelProvider(
        responses=[Message(role="assistant", content=[TextContent(type="text", text="done")])]
    )
    agent = create_coding_agent(model=build_model(provider), cwd=str(tmp_path))

    await agent.run("start")

    messages = provider.calls[0].messages
    assert len(messages) == 2
    preload_block = messages[0].content[0]
    assert isinstance(preload_block, TextContent)
    assert "Repo policy" in preload_block.text
    user_block = messages[1].content[0]
    assert isinstance(user_block, TextContent)
    assert user_block.text == "start"
