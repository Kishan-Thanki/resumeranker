# =============================================================================
# AI-ASSISTED TEST FILE
# Generated with AI coding assistance.
# Do not modify directly. Update the corresponding test-generation instructions
# and regenerate this file when changes are required.
# =============================================================================

from __future__ import annotations

from types import SimpleNamespace
from typing import cast
from unittest.mock import AsyncMock, Mock

import pytest
from pydantic import BaseModel

import screening.llm.client as client_module
from screening.llm.client import LiteLLMClient
from screening.llm.config import LLMConfig


class ExampleResponse(BaseModel):
    """Example structured response returned by the LLM."""

    answer: str


def _make_config(**overrides: object) -> LLMConfig:
    values: dict[str, object] = {
        "model": "openai/gpt-4o-mini",
        "api_key": "test-api-key",
    }
    values.update(overrides)
    return LLMConfig.model_validate(values)


def _make_fake_client(
    response: object | None = None,
) -> tuple[SimpleNamespace, AsyncMock]:
    create = AsyncMock(return_value=response)

    fake_client = SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(
                create=create,
            ),
        ),
    )

    return fake_client, create


def _install_fake_instructor(
    monkeypatch: pytest.MonkeyPatch,
    *,
    response: object | None = None,
) -> tuple[Mock, AsyncMock]:
    fake_client, create = _make_fake_client(response)
    factory = Mock(return_value=fake_client)

    monkeypatch.setattr(
        client_module.instructor,
        "from_litellm",
        factory,
    )
    monkeypatch.setattr(
        client_module.strategy,
        "resolve_client_strategy",
        Mock(
            return_value=(
                client_module.instructor.Mode.JSON_SCHEMA,
                frozenset(
                    {
                        "max_tokens",
                        "temperature",
                        "top_p",
                        "reasoning_effort",
                    }
                ),
            )
        ),
    )

    return factory, create


def test_client_wraps_litellm_async_completion(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    factory, _ = _install_fake_instructor(monkeypatch)

    client = LiteLLMClient(_make_config())

    factory.assert_called_once_with(
        client_module.acompletion,
        mode=client_module.instructor.Mode.JSON_SCHEMA,
    )
    assert isinstance(client, LiteLLMClient)


@pytest.mark.asyncio
async def test_generate_structured_passes_all_configured_options(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    expected = ExampleResponse(answer="Structured response")
    factory, create = _install_fake_instructor(
        monkeypatch,
        response=expected,
    )

    config = _make_config(
        model="openai/gpt-4o-mini",
        api_key="test-api-key",
        api_base="https://example.com/v1",
        timeout_seconds=25.0,
        max_retries=3,
        max_tokens=1024,
        temperature=0.2,
        top_p=0.9,
        reasoning_effort="medium",
    )

    client = LiteLLMClient(config)

    result = await client.generate_structured(
        system_prompt="Return a structured response.",
        user_prompt="Answer the question.",
        response_model=ExampleResponse,
    )

    assert result is expected

    factory.assert_called_once_with(
        client_module.acompletion,
        mode=client_module.instructor.Mode.JSON_SCHEMA,
    )

    create.assert_awaited_once_with(
        model="openai/gpt-4o-mini",
        messages=[
            {
                "role": "system",
                "content": "Return a structured response.",
            },
            {
                "role": "user",
                "content": "Answer the question.",
            },
        ],
        response_model=ExampleResponse,
        max_retries=3,
        timeout=25.0,
        api_key="test-api-key",
        api_base="https://example.com/v1",
        max_tokens=1024,
        temperature=0.2,
        top_p=0.9,
        reasoning_effort="medium",
    )


@pytest.mark.asyncio
async def test_generate_structured_omits_optional_options(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    expected = ExampleResponse(answer="Default configuration")
    _, create = _install_fake_instructor(
        monkeypatch,
        response=expected,
    )

    client = LiteLLMClient(_make_config())

    result = await client.generate_structured(
        system_prompt="System instructions.",
        user_prompt="User instructions.",
        response_model=ExampleResponse,
    )

    assert result is expected

    create.assert_awaited_once_with(
        model="openai/gpt-4o-mini",
        messages=[
            {
                "role": "system",
                "content": "System instructions.",
            },
            {
                "role": "user",
                "content": "User instructions.",
            },
        ],
        response_model=ExampleResponse,
        max_retries=2,
        timeout=90.0,
        api_key="test-api-key",
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "system_prompt",
    [
        "",
        " ",
        "   ",
        None,
        123,
    ],
)
async def test_generate_structured_rejects_invalid_system_prompt(
    monkeypatch: pytest.MonkeyPatch,
    system_prompt: object,
) -> None:
    _, create = _install_fake_instructor(monkeypatch)
    client = LiteLLMClient(_make_config())

    with pytest.raises(
        ValueError,
        match="System prompt cannot be empty",
    ):
        await client.generate_structured(
            system_prompt=cast(str, system_prompt),
            user_prompt="Valid user prompt.",
            response_model=ExampleResponse,
        )

    create.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "user_prompt",
    [
        "",
        " ",
        "   ",
        None,
        123,
    ],
)
async def test_generate_structured_rejects_invalid_user_prompt(
    monkeypatch: pytest.MonkeyPatch,
    user_prompt: object,
) -> None:
    _, create = _install_fake_instructor(monkeypatch)
    client = LiteLLMClient(_make_config())

    with pytest.raises(
        ValueError,
        match="User prompt cannot be empty",
    ):
        await client.generate_structured(
            system_prompt="Valid system prompt.",
            user_prompt=cast(str, user_prompt),
            response_model=ExampleResponse,
        )

    create.assert_not_awaited()


@pytest.mark.asyncio
async def test_generate_structured_rejects_non_pydantic_response_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, create = _install_fake_instructor(monkeypatch)
    client = LiteLLMClient(_make_config())

    with pytest.raises(
        TypeError,
        match="Response model must be a Pydantic model",
    ):
        await client.generate_structured(
            system_prompt="System instructions.",
            user_prompt="User instructions.",
            response_model=cast(type[ExampleResponse], str),
        )

    create.assert_not_awaited()


@pytest.mark.asyncio
async def test_generate_structured_rejects_response_model_instance(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, create = _install_fake_instructor(monkeypatch)
    client = LiteLLMClient(_make_config())

    invalid_model = cast(
        type[ExampleResponse],
        ExampleResponse(answer="Not a model class"),
    )

    with pytest.raises(
        TypeError,
        match="Response model must be a Pydantic model",
    ):
        await client.generate_structured(
            system_prompt="System instructions.",
            user_prompt="User instructions.",
            response_model=invalid_model,
        )

    create.assert_not_awaited()


@pytest.mark.asyncio
async def test_generate_structured_propagates_provider_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, create = _install_fake_instructor(monkeypatch)

    provider_error = RuntimeError("Provider request failed")
    create.side_effect = provider_error

    client = LiteLLMClient(_make_config())

    with pytest.raises(
        RuntimeError,
        match="Provider request failed",
    ) as exc_info:
        await client.generate_structured(
            system_prompt="System instructions.",
            user_prompt="User instructions.",
            response_model=ExampleResponse,
        )

    assert exc_info.value is provider_error
    create.assert_awaited_once()


@pytest.mark.asyncio
async def test_generate_structured_returns_pydantic_response(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    expected = ExampleResponse(answer="Validated response")
    _, create = _install_fake_instructor(
        monkeypatch,
        response=expected,
    )

    client = LiteLLMClient(_make_config())

    result = await client.generate_structured(
        system_prompt="Return an answer.",
        user_prompt="Generate an answer.",
        response_model=ExampleResponse,
    )

    assert isinstance(result, ExampleResponse)
    assert result.answer == "Validated response"
    create.assert_awaited_once()


def test_client_rejects_unsupported_generation_parameters(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _install_fake_instructor(monkeypatch)

    monkeypatch.setattr(
        client_module.strategy,
        "resolve_client_strategy",
        Mock(
            return_value=(
                client_module.instructor.Mode.JSON_SCHEMA,
                frozenset({"temperature"}),
            )
        ),
    )

    with pytest.raises(
        client_module.strategy.LLMStrategyError,
        match="max_tokens",
    ):
        LiteLLMClient(
            _make_config(max_tokens=1024),
        )


def test_client_skips_parameter_metadata_for_custom_endpoint(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _install_fake_instructor(monkeypatch)

    strategy_lookup = Mock(
        return_value=(client_module.instructor.Mode.JSON_SCHEMA, None)
    )
    monkeypatch.setattr(
        client_module.strategy,
        "resolve_client_strategy",
        strategy_lookup,
    )

    config = _make_config(
        api_base="https://example.com/v1",
        max_tokens=1024,
        temperature=0.2,
        top_p=0.9,
        reasoning_effort="medium",
    )

    client = LiteLLMClient(config)

    assert isinstance(client, LiteLLMClient)
    strategy_lookup.assert_called_once_with(config)
