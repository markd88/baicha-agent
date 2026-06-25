from pathlib import Path

from agent.assembly.preload import load_agents_preload_messages
from agent.assembly.runtime_context import RuntimeContext, resolve_runtime_context
from agent.assembly.shared_capabilities import create_shared_agent_capabilities
from foundation.messages import TextContent


def test_resolve_runtime_context_defaults_cwd_and_skills_dirs(tmp_path: Path) -> None:
    context = resolve_runtime_context(cwd=tmp_path)

    assert context == RuntimeContext(
        cwd=tmp_path.resolve(),
        skills_dirs=[str((tmp_path / ".agents" / "skills").resolve())],
    )


def test_resolve_runtime_context_preserves_explicit_skills_dirs(tmp_path: Path) -> None:
    custom_dir = tmp_path / "custom-skills"
    context = resolve_runtime_context(
        cwd=tmp_path,
        skills_dirs=[str(custom_dir)],
    )

    assert context.cwd == tmp_path.resolve()
    assert context.skills_dirs == [str(custom_dir)]


def test_load_agents_preload_messages_reads_agents_markdown(tmp_path: Path) -> None:
    (tmp_path / "AGENTS.md").write_text("Follow repository instructions.")

    messages = load_agents_preload_messages(tmp_path)

    assert len(messages) == 1
    first_block = messages[0].content[0]
    assert isinstance(first_block, TextContent)
    assert "AGENTS.md" in first_block.text
    assert "Follow repository instructions." in first_block.text


def test_create_shared_agent_capabilities_returns_todo_tool_and_two_middlewares(tmp_path: Path) -> None:
    capabilities = create_shared_agent_capabilities([str(tmp_path / ".agents" / "skills")])

    assert [tool.name for tool in capabilities.tools] == ["todo_write"]
    assert len(capabilities.middlewares) == 2
