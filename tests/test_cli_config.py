import json
from pathlib import Path

import pytest

from cli.config import CliConfig, ModelConfigEntry, load_config, resolve_default_model_entry


def write_config(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload))


def test_resolve_default_model_entry_prefers_named_default() -> None:
    config = CliConfig(
        default_model="gpt-4.1",
        models=[
            ModelConfigEntry(name="claude-3", provider="anthropic", env_prefix="ANTHROPIC"),
            ModelConfigEntry(name="gpt-4.1", provider="openai_compatible", env_prefix="OPENAI"),
        ],
    )

    entry = resolve_default_model_entry(config)

    assert entry.name == "gpt-4.1"
    assert entry.provider == "openai_compatible"


def test_resolve_default_model_entry_falls_back_to_first_model() -> None:
    config = CliConfig(
        default_model=None,
        models=[
            ModelConfigEntry(name="first-model", provider="openai_compatible", env_prefix="FIRST"),
            ModelConfigEntry(name="second-model", provider="anthropic", env_prefix="ANTHROPIC"),
        ],
    )

    entry = resolve_default_model_entry(config)

    assert entry.name == "first-model"


def test_resolve_default_model_entry_raises_for_missing_named_default() -> None:
    config = CliConfig(
        default_model="missing-model",
        models=[ModelConfigEntry(name="gpt-4.1", provider="openai_compatible", env_prefix="OPENAI")],
    )

    with pytest.raises(ValueError, match="Default model 'missing-model' not found"):
        resolve_default_model_entry(config)


def test_resolve_default_model_entry_raises_for_empty_models() -> None:
    config = CliConfig(default_model=None, models=[])

    with pytest.raises(ValueError, match="No models configured"):
        resolve_default_model_entry(config)


def test_load_config_reads_json_config_file(tmp_path: Path) -> None:
    config_path = tmp_path / "config.json"
    write_config(
        config_path,
        {
            "default_model": "gpt-4.1",
            "models": [
                {
                    "name": "gpt-4.1",
                    "provider": "openai_compatible",
                    "env_prefix": "OPENAI"
                }
            ],
        },
    )

    config = load_config(config_path)

    assert config.default_model == "gpt-4.1"
    assert config.models == [
        ModelConfigEntry(
            name="gpt-4.1",
            provider="openai_compatible",
            env_prefix="OPENAI",
        )
    ]
