import pytest

from cli.config import ModelConfigEntry
from cli.providers import create_provider
from community.openai_compatible import OpenAICompatibleModelProvider


def test_create_provider_builds_openai_compatible_provider_from_env_prefix(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setenv("OPENAI_BASE_URL", "https://example.com/v1")
    monkeypatch.setenv("OPENAI_MODEL", "openai-runtime-model")
    entry = ModelConfigEntry(
        name="gpt-4.1",
        provider="openai_compatible",
        env_prefix="OPENAI",
    )

    provider = create_provider(entry)

    assert isinstance(provider, OpenAICompatibleModelProvider)
    assert provider.api_key == "test-key"
    assert provider.base_url == "https://example.com/v1"
    assert provider.default_model == "openai-runtime-model"


def test_create_provider_defaults_openai_base_url_when_env_is_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.delenv("OPENAI_BASE_URL", raising=False)
    monkeypatch.delenv("OPENAI_MODEL", raising=False)

    provider = create_provider(
        ModelConfigEntry(name="gpt-4.1", provider="openai_compatible", env_prefix="OPENAI")
    )

    assert isinstance(provider, OpenAICompatibleModelProvider)
    assert provider.base_url == "https://api.openai.com/v1"
    assert provider.default_model == "gpt-4.1"


def test_create_provider_uses_model_specific_env_prefix(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DEEPSEEK_API_KEY", "deepseek-key")
    monkeypatch.setenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com/v1")
    monkeypatch.setenv("DEEPSEEK_MODEL", "deepseek-runtime-model")

    provider = create_provider(
        ModelConfigEntry(name="deepseek-chat", provider="openai_compatible", env_prefix="DEEPSEEK")
    )

    assert isinstance(provider, OpenAICompatibleModelProvider)
    assert provider.api_key == "deepseek-key"
    assert provider.base_url == "https://api.deepseek.com/v1"
    assert provider.default_model == "deepseek-runtime-model"


def test_create_provider_raises_clear_error_when_api_key_is_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_BASE_URL", raising=False)

    with pytest.raises(ValueError, match="Missing required environment variable: OPENAI_API_KEY"):
        create_provider(ModelConfigEntry(name="gpt-4.1", provider="openai_compatible", env_prefix="OPENAI"))


def test_create_provider_rejects_not_implemented_provider() -> None:
    entry = ModelConfigEntry(name="claude-3", provider="anthropic", env_prefix="ANTHROPIC")

    with pytest.raises(NotImplementedError, match="Provider 'anthropic' is not implemented"):
        create_provider(entry)


def test_create_provider_rejects_unsupported_provider() -> None:
    entry = ModelConfigEntry(name="custom-model", provider="custom", env_prefix="CUSTOM")

    with pytest.raises(ValueError, match="Unsupported provider: custom"):
        create_provider(entry)
