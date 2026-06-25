from foundation.model_options import ModelOptions, ThinkingOptions, to_provider_options


def test_to_provider_options_returns_none_for_none():
    assert to_provider_options(None) is None


def test_to_provider_options_omits_unset_fields():
    assert to_provider_options(ModelOptions()) == {}


def test_to_provider_options_serializes_flat_fields():
    assert to_provider_options(
        ModelOptions(model="gpt-4o-mini", max_tokens=1000, temperature=0.2)
    ) == {
        "model": "gpt-4o-mini",
        "max_tokens": 1000,
        "temperature": 0.2,
    }


def test_to_provider_options_serializes_default_thinking_shape():
    assert to_provider_options(ModelOptions(thinking=ThinkingOptions())) == {
        "thinking": {"enabled": True}
    }


def test_to_provider_options_preserves_explicit_thinking_values():
    assert to_provider_options(
        ModelOptions(thinking=ThinkingOptions(enabled=False, budget_tokens=1024))
    ) == {
        "thinking": {"enabled": False, "budget_tokens": 1024}
    }
