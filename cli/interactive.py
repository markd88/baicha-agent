from pathlib import Path

from coding.interactive import run_baicha_code_interactive
from foundation.model import Model

from .config import load_config, resolve_default_model_entry
from .env import load_env_file
from .providers import create_provider

DEFAULT_CONFIG_PATH = Path("config.json")


def run_interactive(config_path: str | Path = DEFAULT_CONFIG_PATH) -> int:
    load_env_file()
    config = load_config(config_path)
    entry = resolve_default_model_entry(config)
    provider = create_provider(entry)
    model = Model(name=entry.name, provider=provider)
    return run_baicha_code_interactive(model=model, cwd=Path.cwd())
