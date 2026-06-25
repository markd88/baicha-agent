import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ModelConfigEntry:
    name: str
    provider: str
    env_prefix: str


@dataclass(frozen=True)
class CliConfig:
    default_model: str | None
    models: list[ModelConfigEntry]


def load_config(config_path: str | Path) -> CliConfig:
    payload = json.loads(Path(config_path).read_text())
    raw_models = payload.get("models", [])
    if not isinstance(raw_models, list):
        raise ValueError("Config field `models` must be a list")

    models = [
        ModelConfigEntry(
            name=model["name"],
            provider=model["provider"],
            env_prefix=model["env_prefix"],
        )
        for model in raw_models
    ]
    default_model = payload.get("default_model")
    if default_model is not None and not isinstance(default_model, str):
        raise ValueError("Config field `default_model` must be a string when present")
    return CliConfig(default_model=default_model, models=models)


def resolve_default_model_entry(config: CliConfig) -> ModelConfigEntry:
    if not config.models:
        raise ValueError("No models configured")
    if config.default_model is None:
        return config.models[0]

    for entry in config.models:
        if entry.name == config.default_model:
            return entry
    raise ValueError(f"Default model {config.default_model!r} not found")
