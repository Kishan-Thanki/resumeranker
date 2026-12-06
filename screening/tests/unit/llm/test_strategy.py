from __future__ import annotations

from typing import Literal
from unittest.mock import Mock

import instructor
import pytest
from pydantic import SecretStr

from screening.llm import strategy
from screening.llm.config import LLMConfig
from screening.llm.strategy import (
    LLMStrategyError,
    get_supported_generation_parameters,
    select_instructor_mode,
)


def _make_config(
    *,
    model: str = "groq/openai/gpt-oss-20b",
    api_base: str | None = None,
    structured_output_mode: Literal["auto", "json_schema", "tools", "json"] = "auto",
) -> LLMConfig:
    return LLMConfig(
        model=model,
        api_key=SecretStr("test-api-key"),
        api_base=api_base,
        structured_output_mode=structured_output_mode,
    )


def _mock_model_resolution(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        strategy,
        "get_llm_provider",
        lambda **kwargs: ("openai/gpt-oss-20b", "groq", None, None),
    )


def test_selects_json_schema_when_supported(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _mock_model_resolution(monkeypatch)

    monkeypatch.setattr(
        strategy,
        "get_model_info",
        lambda **kwargs: {
            "supports_response_schema": True,
            "supports_function_calling": True,
        },
    )

    result = select_instructor_mode(_make_config())

    assert result == instructor.Mode.JSON_SCHEMA


def test_selects_tools_when_json_schema_is_unsupported(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _mock_model_resolution(monkeypatch)

    monkeypatch.setattr(
        strategy,
        "get_model_info",
        lambda **kwargs: {
            "supports_response_schema": False,
            "supports_function_calling": True,
        },
    )

    result = select_instructor_mode(_make_config())

    assert result == instructor.Mode.TOOLS


@pytest.mark.parametrize(
    "model_info",
    [
        {},
        {"supports_response_schema": False},
        {"supports_function_calling": False},
        {
            "supports_response_schema": None,
            "supports_function_calling": None,
        },
    ],
)
def test_raises_when_no_supported_strategy_is_declared(
    monkeypatch: pytest.MonkeyPatch,
    model_info: dict[str, object],
) -> None:
    _mock_model_resolution(monkeypatch)

    monkeypatch.setattr(
        strategy,
        "get_model_info",
        lambda **kwargs: model_info,
    )

    with pytest.raises(LLMStrategyError):
        select_instructor_mode(_make_config())


def test_wraps_model_resolution_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    error = ValueError("Unknown model")

    def fail_resolution(**kwargs: object) -> None:
        raise error

    monkeypatch.setattr(
        strategy,
        "get_llm_provider",
        fail_resolution,
    )

    with pytest.raises(LLMStrategyError) as exc_info:
        select_instructor_mode(_make_config())

    assert exc_info.value.__cause__ is error


def test_wraps_model_metadata_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _mock_model_resolution(monkeypatch)
    error = ValueError("Metadata unavailable")

    def fail_metadata(**kwargs: object) -> None:
        raise error

    monkeypatch.setattr(
        strategy,
        "get_model_info",
        fail_metadata,
    )

    with pytest.raises(LLMStrategyError) as exc_info:
        select_instructor_mode(_make_config())

    assert exc_info.value.__cause__ is error


@pytest.mark.parametrize(
    ("configured_mode", "expected_mode"),
    [
        ("json_schema", instructor.Mode.JSON_SCHEMA),
        ("tools", instructor.Mode.TOOLS),
        ("json", instructor.Mode.JSON),
    ],
)
def test_uses_explicit_mode_for_custom_api_base(
    monkeypatch: pytest.MonkeyPatch,
    configured_mode: Literal["json_schema", "tools"],
    expected_mode: instructor.Mode,
) -> None:
    monkeypatch.setattr(
        strategy,
        "get_llm_provider",
        lambda **kwargs: pytest.fail("Model resolution should be skipped."),
    )

    config = _make_config(
        api_base="https://example.com/v1",
        structured_output_mode=configured_mode,
    )

    assert select_instructor_mode(config) == expected_mode


def test_requires_explicit_mode_for_custom_api_base() -> None:
    config = _make_config(api_base="https://example.com/v1")

    with pytest.raises(
        LLMStrategyError,
        match="Custom API endpoints require an explicit",
    ):
        select_instructor_mode(config)


def test_returns_supported_generation_parameters(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _mock_model_resolution(monkeypatch)

    expected = ["max_tokens", "temperature", "top_p", "reasoning_effort"]
    monkeypatch.setattr(
        strategy,
        "get_supported_openai_params",
        lambda **kwargs: expected,
    )

    result = get_supported_generation_parameters(_make_config())

    assert result == frozenset(expected)


def test_returns_none_for_custom_api_base(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    resolver = pytest.MonkeyPatch()
    resolver.setattr(
        strategy,
        "get_llm_provider",
        lambda **kwargs: pytest.fail("Model resolution should be skipped."),
    )

    try:
        result = get_supported_generation_parameters(
            _make_config(api_base="https://example.com/v1"),
        )
    finally:
        resolver.undo()

    assert result is None


def test_raises_when_supported_parameters_are_unknown(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _mock_model_resolution(monkeypatch)
    monkeypatch.setattr(
        strategy,
        "get_supported_openai_params",
        lambda **kwargs: None,
    )

    with pytest.raises(
        LLMStrategyError,
        match="Unable to determine supported generation parameters",
    ):
        get_supported_generation_parameters(_make_config())


def test_wraps_generation_parameter_lookup_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _mock_model_resolution(monkeypatch)
    error = ValueError("Parameter metadata unavailable")

    def fail_lookup(**kwargs: object) -> None:
        raise error

    monkeypatch.setattr(
        strategy,
        "get_supported_openai_params",
        fail_lookup,
    )

    with pytest.raises(LLMStrategyError) as exc_info:
        get_supported_generation_parameters(_make_config())

    assert exc_info.value.__cause__ is error


def test_passes_resolved_model_and_provider_to_parameter_lookup(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _mock_model_resolution(monkeypatch)
    captured: dict[str, object] = {}

    def lookup(**kwargs: object) -> list[str]:
        captured.update(kwargs)
        return ["temperature"]

    monkeypatch.setattr(
        strategy,
        "get_supported_openai_params",
        lookup,
    )

    get_supported_generation_parameters(_make_config())

    assert captured == {
        "model": "openai/gpt-oss-20b",
        "custom_llm_provider": "groq",
    }


def test_resolves_provider_only_once_for_client_strategy(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    resolver = Mock(return_value=("openai/gpt-oss-20b", "groq", None, None))
    monkeypatch.setattr(strategy, "get_llm_provider", resolver)
    monkeypatch.setattr(
        strategy,
        "get_model_info",
        lambda **kwargs: {
            "supports_response_schema": True,
            "supports_function_calling": True,
        },
    )
    monkeypatch.setattr(
        strategy,
        "get_supported_openai_params",
        lambda **kwargs: ["temperature", "max_tokens"],
    )

    mode, parameters = strategy.resolve_client_strategy(_make_config())

    assert mode == instructor.Mode.JSON_SCHEMA
    assert parameters == frozenset({"temperature", "max_tokens"})
    resolver.assert_called_once()


def test_resolves_explicit_strategy_for_custom_api_base(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail_lookup(**kwargs: object) -> None:
        pytest.fail("Provider metadata lookup should be skipped.")

    monkeypatch.setattr(strategy, "get_llm_provider", fail_lookup)
    monkeypatch.setattr(strategy, "get_model_info", fail_lookup)
    monkeypatch.setattr(strategy, "get_supported_openai_params", fail_lookup)

    config = _make_config(
        api_base="https://example.com/v1",
        structured_output_mode="json_schema",
    )

    mode, parameters = strategy.resolve_client_strategy(config)

    assert mode == instructor.Mode.JSON_SCHEMA
    assert parameters is None
