from pathlib import Path

from coding.interactive import run_baicha_code_interactive
from foundation.mock_model_provider import MockModelProvider
from foundation.model import Model


def test_run_baicha_code_interactive_wires_commands_and_agent_factory(monkeypatch, tmp_path: Path) -> None:
    created: dict[str, object] = {}
    model = Model(name="mock-model", provider=MockModelProvider())

    monkeypatch.setattr(
        "coding.interactive.load_available_commands",
        lambda skills_dirs: ["help", "review"],
    )

    def fake_create_baicha_code_agent(**kwargs):
        created["agent_kwargs"] = kwargs
        return object()

    class FakeApp:
        async def ask_user_question(self, params):
            return params

        async def ask_tool_approval(self, tool_use):
            return "allow_once"

    def fake_run_textual_app(*, agent=None, commands, cwd, agent_factory=None):
        created["run_textual_app"] = {
            "agent": agent,
            "commands": commands,
            "cwd": cwd,
            "agent_factory": agent_factory,
        }
        if agent_factory is not None:
            created["built_agent"] = agent_factory(FakeApp())

    monkeypatch.setattr("coding.interactive.create_baicha_code_agent", fake_create_baicha_code_agent)
    monkeypatch.setattr("coding.interactive.run_textual_app", fake_run_textual_app)

    exit_code = run_baicha_code_interactive(model=model, cwd=tmp_path)

    assert exit_code == 0
    assert created["agent_kwargs"]["cwd"] == str(tmp_path)
    assert created["agent_kwargs"]["skills_dirs"] == [str(tmp_path / ".agents" / "skills")]
    assert callable(created["agent_kwargs"]["ask_user_question"])
    assert callable(created["agent_kwargs"]["ask_tool_approval"])
    assert created["run_textual_app"]["commands"] == ["help", "review"]
    assert created["run_textual_app"]["cwd"] == str(tmp_path)
    assert created["run_textual_app"]["agent"] is None
    assert created["run_textual_app"]["agent_factory"] is not None
    assert created["built_agent"] is not None
