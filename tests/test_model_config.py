"""Model-specific parameters: Claude gets neither top_p nor temperature."""

from custom_components.extended_openai_conversation.helpers import get_model_config


def test_claude_omits_sampling_params() -> None:
    cfg = get_model_config("claude-sonnet-5-5")
    assert not cfg["supports_top_p"]
    assert not cfg["supports_temperature"]
    assert cfg["supports_max_tokens"]


def test_other_models_unchanged() -> None:
    assert get_model_config("gpt-4o")["supports_top_p"]
    assert get_model_config("sonnet")["supports_temperature"]  # Gateway-Alias bleibt wie bisher
    assert not get_model_config("gpt-5-mini")["supports_top_p"]
