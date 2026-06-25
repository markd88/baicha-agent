from pathlib import Path

from cli.config import CliConfig, ModelConfigEntry
from cli.interactive import run_interactive


def test_run_interactive_bootstraps_model_then_delegates_to_baicha_code(monkeypatch, tmp_path: Path) -> None:
    created: dict[str, object] = {}

    monkeypatch.setattr(
        "cli.interactive.load_config",
        lambda path: CliConfig(
            default_model="gpt-4.1",
            models=[
                ModelConfigEntry(
                    name="gpt-4.1",
                    provider="openai_compatible",
                    env_prefix="OPENAI",
                )
            ],
        ),
    )
    monkeypatch.setattr(
        "cli.interactive.resolve_default_model_entry",
        lambda config: config.models[0],
    )
    monkeypatch.setattr("cli.interactive.create_provider", lambda entry: object())

    def fake_run_baicha_code_interactive(*, model, cwd):
        created["model"] = model
        created["cwd"] = cwd
        return 0

    monkeypatch.setattr("cli.interactive.run_baicha_code_interactive", fake_run_baicha_code_interactive)

    exit_code = run_interactive(tmp_path / "config.json")

    assert exit_code == 0
    assert created["cwd"] == Path.cwd()
    assert created["model"].name == "gpt-4.1"
