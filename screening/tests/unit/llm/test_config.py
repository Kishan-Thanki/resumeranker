# =============================================================================
# AI-ASSISTED TEST FILE
# Generated with AI coding assistance.
# Do not modify directly. Update the corresponding test-generation instructions
# and regenerate this file when changes are required.
# =============================================================================

from __future__ import annotations

from typing import Literal, cast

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
    "LLM_TEMPERATURE",
    "LLM_TOP_P",
    "LLM_REASONING_EFFORT",
    "LLM_STRUCTURED_OUTPUT_MODE",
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
    monkeypatch.setenv("LLM_TEMPERATURE", "0.2")
    monkeypatch.setenv("LLM_TOP_P", "0.9")
    monkeypatch.setenv("LLM_REASONING_EFFORT", "medium")
    monkeypatch.setenv("LLM_STRUCTURED_OUTPUT_MODE", "tools")

    config = load()

    assert config.model == "openai/gpt-4o-mini"
    assert isinstance(config.api_key, SecretStr)
    assert config.api_key.get_secret_value() == "test-api-key"
    assert config.api_base == "https://example.com/v1"
    assert config.timeout_seconds == 25.5
    assert config.max_retries == 3
    assert config.max_tokens == 2048
    assert config.temperature == 0.2
    assert config.top_p == 0.9
    assert config.reasoning_effort == "medium"
    assert config.structured_output_mode == "tools"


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
    assert config.temperature is None
    assert config.top_p is None
    assert config.reasoning_effort is None
    assert config.max_tokens is None
    assert config.structured_output_mode == "auto"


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
        ("LLM_TEMPERATURE", "-0.1"),
        ("LLM_TEMPERATURE", "2.1"),
        ("LLM_TEMPERATURE", "inf"),
        ("LLM_TEMPERATURE", "nan"),
        ("LLM_TEMPERATURE", "invalid"),
        ("LLM_TOP_P", "-0.1"),
        ("LLM_TOP_P", "1.1"),
        ("LLM_TOP_P", "inf"),
        ("LLM_TOP_P", "nan"),
        ("LLM_TOP_P", "invalid"),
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
    monkeypatch.setenv("LLM_TEMPERATURE", " ")
    monkeypatch.setenv("LLM_TOP_P", "")
    monkeypatch.setenv("LLM_REASONING_EFFORT", " ")

    config = load()

    assert config.api_base is None
    assert config.max_tokens is None
    assert config.timeout_seconds == 90.0
    assert config.max_retries == 2
    assert config.temperature is None
    assert config.top_p is None
    assert config.reasoning_effort is None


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


def test_config_rejects_whitespace_only_reasoning_effort() -> None:
    with pytest.raises(ValidationError):
        LLMConfig(
            model="openai/gpt-4o-mini",
            api_key=SecretStr("test-api-key"),
            reasoning_effort="   ",
        )


@pytest.mark.parametrize(
    "mode",
    ["auto", "json_schema", "tools", "json"],
)
def test_config_accepts_structured_output_modes(
    mode: Literal["auto", "json_schema", "tools", "json"],
) -> None:
    config = LLMConfig(
        model="openai/gpt-4o-mini",
        api_key=SecretStr("test-api-key"),
        structured_output_mode=mode,
    )

    assert config.structured_output_mode == mode


@pytest.mark.parametrize(
    "mode",
    ["", "invalid", "JSON_SCHEMA"],
)
def test_config_rejects_invalid_structured_output_modes(mode: str) -> None:
    with pytest.raises(ValidationError):
        LLMConfig(
            model="openai/gpt-4o-mini",
            api_key=SecretStr("test-api-key"),
            structured_output_mode=cast(
                Literal["auto", "json_schema", "tools"],
                mode,
            ),
        )


def test_load_treats_blank_structured_output_mode_as_unset(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _clear_environment(monkeypatch)
    _set_required_environment(monkeypatch)
    monkeypatch.setenv("LLM_STRUCTURED_OUTPUT_MODE", " ")

    config = load()

    assert config.structured_output_mode == "auto"
