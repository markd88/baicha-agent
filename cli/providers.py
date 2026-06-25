import os

from community.openai_compatible import OpenAICompatibleModelProvider
from foundation.model_provider import ModelProvider

from .config import ModelConfigEntry

_ENV_API_KEY_SUFFIX = "API_KEY"
_ENV_BASE_URL_SUFFIX = "BASE_URL"
_ENV_MODEL_SUFFIX = "MODEL"
_OPENAI_DEFAULT_BASE_URL = "https://api.openai.com/v1"


def create_provider(entry: ModelConfigEntry) -> ModelProvider:
    if entry.provider == "openai_compatible":
        api_key_env = _env_name(entry.env_prefix, _ENV_API_KEY_SUFFIX)
        api_key = os.environ.get(api_key_env, "")
        if not api_key:
            raise ValueError(f"Missing required environment variable: {api_key_env}")

        return OpenAICompatibleModelProvider(
            api_key=api_key,
            base_url=os.environ.get(
                _env_name(entry.env_prefix, _ENV_BASE_URL_SUFFIX),
                _OPENAI_DEFAULT_BASE_URL,
            ),
            default_model=os.environ.get(
                _env_name(entry.env_prefix, _ENV_MODEL_SUFFIX),
                entry.name,
            ),
        )
    if entry.provider == "anthropic":
        raise NotImplementedError("Provider 'anthropic' is not implemented yet")
    raise ValueError(f"Unsupported provider: {entry.provider}")


def _env_name(prefix: str, suffix: str) -> str:
    return f"{prefix}_{suffix}"
