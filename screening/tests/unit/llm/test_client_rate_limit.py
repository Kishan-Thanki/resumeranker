"""Verify rate-limit retries through both LLM client modes."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import instructor
import pytest
from pydantic import BaseModel, SecretStr

import screening.llm.client as client_module
import screening.llm.rate_limit as rate_limit_module
from screening.llm.client import LiteLLMClient
from screening.llm.config import LLMConfig


class ExampleResponse(BaseModel):
    answer: str


class FakeRateLimitError(Exception):
    pass


@pytest.fixture
def retry_setup(monkeypatch: pytest.MonkeyPatch) -> AsyncMock:
    sleep = AsyncMock()

    monkeypatch.setattr(rate_limit_module, "RateLimitError", FakeRateLimitError)
    monkeypatch.setattr(rate_limit_module.asyncio, "sleep", sleep)
    monkeypatch.setattr(
        client_module.strategy,
        "resolve_client_strategy",
        Mock(return_value=(instructor.Mode.JSON_SCHEMA, None)),
    )

    return sleep


@pytest.mark.asyncio
async def test_instructor_client_recovers_from_rate_limit(
    monkeypatch: pytest.MonkeyPatch,
    retry_setup: AsyncMock,
) -> None:
    expected = ExampleResponse(answer="Success")

    create = AsyncMock(
        side_effect=[
            FakeRateLimitError("Temporary rate limit"),
            expected,
        ],
    )

    fake_instructor = SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(create=create),
        ),
    )

    monkeypatch.setattr(
        client_module.instructor,
        "from_litellm",
        Mock(return_value=fake_instructor),
    )

    client = LiteLLMClient(
        LLMConfig(
            model="openai/test-model",
            api_key=SecretStr("test-key"),
            structured_output_mode="json_schema",
        )
    )

    result = await client.generate_structured(
        system_prompt="Return JSON.",
        user_prompt="Return an answer.",
        response_model=ExampleResponse,
    )

    assert result == expected
    assert create.await_count == 2
    retry_setup.assert_awaited_once_with(5.0)


@pytest.mark.asyncio
async def test_strict_client_recovers_from_rate_limit(
    monkeypatch: pytest.MonkeyPatch,
    retry_setup: AsyncMock,
) -> None:
    response = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(
                    content='{"answer":"Success"}',
                )
            )
        ]
    )

    completion = AsyncMock(
        side_effect=[
            FakeRateLimitError("Temporary rate limit"),
            response,
        ],
    )

    monkeypatch.setattr(client_module, "acompletion", completion)

    client = LiteLLMClient(
        LLMConfig(
            model="openai/test-model",
            api_key=SecretStr("test-key"),
            structured_output_mode="strict_json_schema",
        )
    )

    result = await client.generate_structured(
        system_prompt="Return JSON.",
        user_prompt="Return an answer.",
        response_model=ExampleResponse,
    )

    assert result == ExampleResponse(answer="Success")
    assert completion.await_count == 2
    retry_setup.assert_awaited_once_with(5.0)
