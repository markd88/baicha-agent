import pytest

from cli.commands import run_command
from cli.main import main


def test_main_routes_no_args_to_interactive(monkeypatch: pytest.MonkeyPatch) -> None:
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


def test_main_routes_args_to_command_mode(monkeypatch: pytest.MonkeyPatch) -> None:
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
