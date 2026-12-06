from __future__ import annotations

import instructor
from litellm import (
    get_llm_provider,
    get_model_info,
    get_supported_openai_params,
)

from screening.llm.config import LLMConfig


class LLMStrategyError(RuntimeError):
    """Raised when a compatible LLM strategy cannot be selected."""


def _resolve_provider(
    config: LLMConfig,
) -> tuple[str, str, str | None]:
    """Resolve the model and provider once."""

    model, provider, api_base, _ = get_llm_provider(
        model=config.model,
        api_base=config.api_base,
    )

    return model, provider, api_base


def _select_mode(
    config: LLMConfig,
    resolved_provider: tuple[str, str, str | None] | None = None,
) -> instructor.Mode:
    """Select a structured-output mode."""

    explicit_modes = {
        "json_schema": instructor.Mode.JSON_SCHEMA,
        "tools": instructor.Mode.TOOLS,
        "json": instructor.Mode.JSON,
        "strict_json_schema": instructor.Mode.JSON_SCHEMA,
    }

    if config.structured_output_mode in explicit_modes:
        return explicit_modes[config.structured_output_mode]

    if config.api_base is not None:
        raise LLMStrategyError(
            "Custom API endpoints require an explicit "
            "LLM_STRUCTURED_OUTPUT_MODE: 'json_schema' or 'tools'."
        )

    try:
        model, provider, api_base = (
            resolved_provider
            if resolved_provider is not None
            else _resolve_provider(config)
        )

        model_info = get_model_info(
            model=model,
            custom_llm_provider=provider,
            api_base=api_base,
        )
    except Exception as exc:
        raise LLMStrategyError(
            f"Unable to resolve model provider for model '{config.model}'."
        ) from exc

    if model_info.get("supports_response_schema") is True:
        return instructor.Mode.JSON_SCHEMA

    if model_info.get("supports_function_calling") is True:
        return instructor.Mode.TOOLS

    raise LLMStrategyError(
        f"Model '{config.model}' does not explicitly declare support "
        "for JSON Schema or function calling."
    )


def _get_supported_parameters(
    config: LLMConfig,
    resolved_provider: tuple[str, str, str | None] | None = None,
) -> frozenset[str] | None:
    """Retrieve supported generation parameters."""

    if config.api_base is not None:
        return None

    try:
        model, provider, _ = (
            resolved_provider
            if resolved_provider is not None
            else _resolve_provider(config)
        )

        parameters = get_supported_openai_params(
            model=model,
            custom_llm_provider=provider,
        )
    except Exception as exc:
        raise LLMStrategyError(
            f"Unable to determine supported generation parameters for "
            f"model '{config.model}'."
        ) from exc

    if parameters is None:
        raise LLMStrategyError(
            f"Unable to determine supported generation parameters for "
            f"model '{config.model}'."
        )

    return frozenset(parameters)


def select_instructor_mode(config: LLMConfig) -> instructor.Mode:
    """Select an explicit or model-supported structured-output mode."""

    return _select_mode(config)


def get_supported_generation_parameters(
    config: LLMConfig,
) -> frozenset[str] | None:
    """Return supported generation parameters for a known provider."""

    return _get_supported_parameters(config)


def resolve_client_strategy(
    config: LLMConfig,
) -> tuple[instructor.Mode, frozenset[str] | None]:
    """Resolve the structured-output mode and generation parameters."""

    if config.api_base is not None:
        return (
            _select_mode(config),
            _get_supported_parameters(config),
        )

    try:
        resolved_provider = _resolve_provider(config)
    except Exception as exc:
        raise LLMStrategyError(
            f"Unable to resolve model provider for model '{config.model}'."
        ) from exc

    mode = _select_mode(config, resolved_provider)
    parameters = _get_supported_parameters(config, resolved_provider)

    return mode, parameters
