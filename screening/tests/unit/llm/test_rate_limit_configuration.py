"""Tests for configurable provider rate-limit retries."""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest
from pydantic import ValidationError

from screening.llm import rate_limit
from screening.llm.config import LLMConfig, load


class FakeRateLimitError(Exception):
    pass


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("rate_limit_max_retries", -1),
        ("rate_limit_max_retries", 6),
        ("rate_limit_initial_delay_seconds", 0),
        ("rate_limit_initial_delay_seconds", -1),
        ("rate_limit_initial_delay_seconds", "nan"),
        ("rate_limit_max_delay_seconds", 0),
        ("rate_limit_max_delay_seconds", "inf"),
    ],
)
def test_invalid_retry_configuration(
    field: str,
    value: object,
) -> None:
    with pytest.raises(ValidationError):
        LLMConfig.model_validate(
            {
                "model": "openai/test",
                "api_key": "test-key",
                field: value,
            }
        )


def test_retry_configuration_from_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("LLM_MODEL", "openai/test")
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setenv("LLM_RATE_LIMIT_MAX_RETRIES", "4")
    monkeypatch.setenv("LLM_RATE_LIMIT_INITIAL_DELAY_SECONDS", "1.5")
    monkeypatch.setenv("LLM_RATE_LIMIT_MAX_DELAY_SECONDS", "12")

    config = load()

    assert config.rate_limit_max_retries == 4
    assert config.rate_limit_initial_delay_seconds == 1.5
    assert config.rate_limit_max_delay_seconds == 12


@pytest.mark.asyncio
async def test_custom_retry_limits(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sleep = AsyncMock()
    monkeypatch.setattr(rate_limit.asyncio, "sleep", sleep)
    monkeypatch.setattr(rate_limit, "RateLimitError", FakeRateLimitError)

    operation = AsyncMock(
        side_effect=[
            FakeRateLimitError(),
            FakeRateLimitError(),
            "success",
        ]
    )

    result = await rate_limit.retry_rate_limit(
        operation,
        max_retries=2,
        initial_delay_seconds=1.5,
        max_delay_seconds=2.0,
    )

    assert result == "success"
    assert [call.args[0] for call in sleep.await_args_list] == [
        1.5,
        2.0,
    ]


@pytest.mark.asyncio
async def test_zero_retries(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sleep = AsyncMock()
    monkeypatch.setattr(rate_limit.asyncio, "sleep", sleep)
    monkeypatch.setattr(rate_limit, "RateLimitError", FakeRateLimitError)

    operation = AsyncMock(side_effect=FakeRateLimitError())

    with pytest.raises(FakeRateLimitError):
        await rate_limit.retry_rate_limit(
            operation,
            max_retries=0,
        )

    operation.assert_awaited_once()
    sleep.assert_not_awaited()
