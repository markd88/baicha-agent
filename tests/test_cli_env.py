import os
from pathlib import Path

from cli.env import load_env_file


def test_load_env_file_sets_missing_environment_values(tmp_path: Path, monkeypatch) -> None:
    env_path = tmp_path / ".env"
    env_path.write_text(
        "OPENAI_API_KEY=from-file\nOPENAI_BASE_URL=https://example.com/v1\n# comment\n"
    )
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_BASE_URL", raising=False)

    load_env_file(env_path)

    assert os.environ["OPENAI_API_KEY"] == "from-file"
    assert os.environ["OPENAI_BASE_URL"] == "https://example.com/v1"


def test_load_env_file_does_not_override_existing_values(tmp_path: Path, monkeypatch) -> None:
    env_path = tmp_path / ".env"
    env_path.write_text("OPENAI_API_KEY=from-file\n")
    monkeypatch.setenv("OPENAI_API_KEY", "from-shell")

    load_env_file(env_path)

    assert os.environ["OPENAI_API_KEY"] == "from-shell"
