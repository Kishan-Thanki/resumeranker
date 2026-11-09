# =============================================================================
# AI-ASSISTED TEST FILE
# Generated with AI coding assistance.
# Do not modify directly. Update the corresponding test-generation instructions
# and regenerate this file when changes are required.
# =============================================================================

from __future__ import annotations

import pytest
from pydantic import SecretStr, ValidationError

from screening.llm.config import LLMConfig, load

_ENVIRONMENT_VARIABLES = (
    "LLM_MODEL",
    "LLM_API_KEY",
    "LLM_API_BASE",
    "LLM_TIMEOUT_SECONDS",
    "LLM_MAX_RETRIES",
    "LLM_MAX_TOKENS",
)


def _clear_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for variable in _ENVIRONMENT_VARIABLES:
        monkeypatch.delenv(variable, raising=False)


def _set_required_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_MODEL", "openai/gpt-4o-mini")
    monkeypatch.setenv("LLM_API_KEY", "test-api-key")


def test_load_reads_all_environment_variables(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _clear_environment(monkeypatch)

    monkeypatch.setenv("LLM_MODEL", "openai/gpt-4o-mini")
    monkeypatch.setenv("LLM_API_KEY", "test-api-key")
    monkeypatch.setenv("LLM_API_BASE", "https://example.com/v1")
    monkeypatch.setenv("LLM_TIMEOUT_SECONDS", "25.5")
    monkeypatch.setenv("LLM_MAX_RETRIES", "3")
    monkeypatch.setenv("LLM_MAX_TOKENS", "2048")

    config = load()

    assert config.model == "openai/gpt-4o-mini"
    assert isinstance(config.api_key, SecretStr)
    assert config.api_key.get_secret_value() == "test-api-key"
    assert config.api_base == "https://example.com/v1"
    assert config.timeout_seconds == 25.5
    assert config.max_retries == 3
    assert config.max_tokens == 2048


def test_load_uses_defaults_for_optional_environment_variables(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _clear_environment(monkeypatch)
    _set_required_environment(monkeypatch)

    config = load()

    assert config.model == "openai/gpt-4o-mini"
    assert config.api_key.get_secret_value() == "test-api-key"
    assert config.api_base is None
    assert config.timeout_seconds == 90.0
    assert config.max_retries == 2
    assert config.max_tokens is None


def test_load_requires_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _clear_environment(monkeypatch)
    monkeypatch.setenv("LLM_API_KEY", "test-api-key")

    with pytest.raises(ValidationError):
        load()


def test_load_requires_api_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _clear_environment(monkeypatch)
    monkeypatch.setenv("LLM_MODEL", "openai/gpt-4o-mini")

    with pytest.raises(ValidationError):
        load()


@pytest.mark.parametrize(
    "model",
    [
        "",
        " ",
        "   ",
    ],
)
def test_load_rejects_empty_model(
    monkeypatch: pytest.MonkeyPatch,
    model: str,
) -> None:
    _clear_environment(monkeypatch)
    monkeypatch.setenv("LLM_MODEL", model)
    monkeypatch.setenv("LLM_API_KEY", "test-api-key")

    with pytest.raises(ValidationError):
        load()


@pytest.mark.parametrize(
    "api_key",
    [
        "",
        " ",
        "   ",
        "\t\n",
    ],
)
def test_load_rejects_empty_api_key(
    monkeypatch: pytest.MonkeyPatch,
    api_key: str,
) -> None:
    _clear_environment(monkeypatch)
    monkeypatch.setenv("LLM_MODEL", "openai/gpt-4o-mini")
    monkeypatch.setenv("LLM_API_KEY", api_key)

    with pytest.raises(ValidationError):
        load()


@pytest.mark.parametrize(
    ("environment_variable", "value"),
    [
        ("LLM_TIMEOUT_SECONDS", "0"),
        ("LLM_TIMEOUT_SECONDS", "-1"),
        ("LLM_TIMEOUT_SECONDS", "inf"),
        ("LLM_TIMEOUT_SECONDS", "nan"),
        ("LLM_MAX_RETRIES", "-1"),
        ("LLM_MAX_RETRIES", "6"),
        ("LLM_MAX_RETRIES", "invalid"),
        ("LLM_MAX_TOKENS", "0"),
        ("LLM_MAX_TOKENS", "-10"),
        ("LLM_MAX_TOKENS", "invalid"),
    ],
)
def test_load_rejects_invalid_environment_values(
    monkeypatch: pytest.MonkeyPatch,
    environment_variable: str,
    value: str,
) -> None:
    _clear_environment(monkeypatch)
    _set_required_environment(monkeypatch)
    monkeypatch.setenv(environment_variable, value)

    with pytest.raises(ValidationError):
        load()


def test_load_strips_whitespace_from_string_values(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _clear_environment(monkeypatch)

    monkeypatch.setenv("LLM_MODEL", "  openai/gpt-4o-mini  ")
    monkeypatch.setenv("LLM_API_KEY", "  test-api-key  ")
    monkeypatch.setenv("LLM_API_BASE", "  https://example.com/v1  ")

    config = load()

    assert config.model == "openai/gpt-4o-mini"
    assert config.api_key.get_secret_value() == "test-api-key"
    assert config.api_base == "https://example.com/v1"


def test_load_treats_blank_optional_values_as_unset(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _clear_environment(monkeypatch)
    _set_required_environment(monkeypatch)

    monkeypatch.setenv("LLM_API_BASE", " ")
    monkeypatch.setenv("LLM_MAX_TOKENS", "")
    monkeypatch.setenv("LLM_TIMEOUT_SECONDS", " ")
    monkeypatch.setenv("LLM_MAX_RETRIES", "")

    config = load()

    assert config.api_base is None
    assert config.max_tokens is None
    assert config.timeout_seconds == 90.0
    assert config.max_retries == 2


def test_config_requires_api_key() -> None:
    with pytest.raises(ValidationError):
        LLMConfig(model="openai/gpt-4o-mini")  # type: ignore[call-arg]


def test_config_is_immutable() -> None:
    config = LLMConfig(
        model="openai/gpt-4o-mini",
        api_key=SecretStr("test-api-key"),
    )

    with pytest.raises(ValidationError):
        config.model = "another-provider/model"  # type: ignore[misc]


def test_config_rejects_unknown_fields() -> None:
    with pytest.raises(ValidationError):
        LLMConfig.model_validate(
            {
                "model": "openai/gpt-4o-mini",
                "api_key": "test-api-key",
                "unknown_setting": "value",
            },
        )


def test_api_key_is_masked_when_displayed() -> None:
    config = LLMConfig(
        model="openai/gpt-4o-mini",
        api_key=SecretStr("sensitive-test-key"),
    )

    assert str(config.api_key) != "sensitive-test-key"
    assert "sensitive-test-key" not in repr(config)


def test_config_rejects_whitespace_only_secret_key() -> None:
    with pytest.raises(ValidationError):
        LLMConfig(
            model="openai/gpt-4o-mini",
            api_key=SecretStr("   "),
        )
