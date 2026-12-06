from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import instructor
import pytest
from pydantic import BaseModel, ValidationError

import screening.llm.client as client_module
from screening.llm.client import LiteLLMClient
from screening.llm.config import LLMConfig


class ExampleResponse(BaseModel):
    answer: str


def _config(**overrides: object) -> LLMConfig:
    values: dict[str, object] = {
        "model": "openai/openai/gpt-oss-20b",
        "api_key": "test-api-key",
        "api_base": "https://api.groq.com/openai/v1",
        "structured_output_mode": "strict_json_schema",
        "max_retries": 0,
        "max_tokens": 8192,
        "reasoning_effort": "low",
    }
    values.update(overrides)
    return LLMConfig.model_validate(values)


def _response(content: str) -> SimpleNamespace:
    return SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(content=content),
            )
        ]
    )


def _install_strategy_mock(monkeypatch: pytest.MonkeyPatch) -> Mock:
    resolver = Mock(
        return_value=(instructor.Mode.JSON_SCHEMA, None),
    )
    monkeypatch.setattr(
        client_module.strategy,
        "resolve_client_strategy",
        resolver,
    )
    return resolver


@pytest.mark.asyncio
async def test_strict_client_sends_strict_schema_and_validates_response(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    resolver = _install_strategy_mock(monkeypatch)
    instructor_factory = Mock()
    completion = AsyncMock(
        return_value=_response('{"answer":"Validated response"}'),
    )

    monkeypatch.setattr(
        client_module.instructor,
        "from_litellm",
        instructor_factory,
    )
    monkeypatch.setattr(client_module, "acompletion", completion)

    client = LiteLLMClient(_config())

    result = await client.generate_structured(
        system_prompt="Extract an answer.",
        user_prompt="The answer is 42.",
        response_model=ExampleResponse,
    )

    assert result == ExampleResponse(answer="Validated response")
    resolver.assert_called_once()
    instructor_factory.assert_not_called()
    completion.assert_awaited_once()

    assert completion.await_args is not None
    assert completion.await_args is not None
    options = completion.await_args.kwargs

    assert options["model"] == "openai/openai/gpt-oss-20b"
    assert options["api_key"] == "test-api-key"
    assert options["api_base"] == "https://api.groq.com/openai/v1"
    assert options["max_tokens"] == 8192
    assert options["reasoning_effort"] == "low"

    response_format = options["response_format"]

    assert response_format["type"] == "json_schema"
    assert response_format["json_schema"]["strict"] is True
    assert response_format["json_schema"]["name"] == "exampleresponse"
    assert response_format["json_schema"]["schema"]["required"] == ["answer"]


@pytest.mark.asyncio
async def test_strict_client_retries_pydantic_validation_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _install_strategy_mock(monkeypatch)

    completion = AsyncMock(
        side_effect=[
            _response('{"answer":null}'),
            _response('{"answer":"Corrected"}'),
        ],
    )
    monkeypatch.setattr(client_module, "acompletion", completion)

    client = LiteLLMClient(_config(max_retries=1))

    result = await client.generate_structured(
        system_prompt="Extract an answer.",
        user_prompt="The answer is 42.",
        response_model=ExampleResponse,
    )

    assert result == ExampleResponse(answer="Corrected")
    assert completion.await_count == 2

    retried_messages = completion.await_args_list[1].kwargs["messages"]

    assert len(retried_messages) == 4
    assert retried_messages[2]["role"] == "assistant"
    assert retried_messages[2]["content"] == '{"answer":null}'
    assert "Pydantic validation rules" in retried_messages[3]["content"]


@pytest.mark.asyncio
async def test_strict_client_raises_after_validation_retries_are_exhausted(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _install_strategy_mock(monkeypatch)

    completion = AsyncMock(return_value=_response('{"answer":null}'))
    monkeypatch.setattr(client_module, "acompletion", completion)

    client = LiteLLMClient(_config(max_retries=0))

    with pytest.raises(ValidationError):
        await client.generate_structured(
            system_prompt="Extract an answer.",
            user_prompt="The answer is 42.",
            response_model=ExampleResponse,
        )

    completion.assert_awaited_once()


@pytest.mark.asyncio
async def test_strict_client_rejects_empty_provider_response(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _install_strategy_mock(monkeypatch)

    completion = AsyncMock(return_value=_response(""))
    monkeypatch.setattr(client_module, "acompletion", completion)

    client = LiteLLMClient(_config())

    with pytest.raises(RuntimeError, match="empty structured response"):
        await client.generate_structured(
            system_prompt="Extract an answer.",
            user_prompt="The answer is 42.",
            response_model=ExampleResponse,
        )


@pytest.mark.asyncio
async def test_strict_client_omits_unconfigured_api_base(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _install_strategy_mock(monkeypatch)

    completion = AsyncMock(
        return_value=_response('{"answer":"Validated"}'),
    )
    monkeypatch.setattr(client_module, "acompletion", completion)

    client = LiteLLMClient(_config(api_base=None))

    result = await client.generate_structured(
        system_prompt="Extract an answer.",
        user_prompt="The answer is 42.",
        response_model=ExampleResponse,
    )

    assert result.answer == "Validated"
    assert completion.await_args is not None
    assert "api_base" not in completion.await_args.kwargs


@pytest.mark.asyncio
async def test_non_strict_client_requires_initialized_instructor_client(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    factory = Mock(return_value=object())
    monkeypatch.setattr(
        client_module.instructor,
        "from_litellm",
        factory,
    )
    monkeypatch.setattr(
        client_module.strategy,
        "resolve_client_strategy",
        Mock(return_value=(instructor.Mode.JSON, None)),
    )

    client = LiteLLMClient(
        _config(structured_output_mode="json"),
    )
    client._client = None

    with pytest.raises(
        RuntimeError,
        match="Instructor client is not initialized",
    ):
        await client.generate_structured(
            system_prompt="Extract an answer.",
            user_prompt="The answer is 42.",
            response_model=ExampleResponse,
        )
