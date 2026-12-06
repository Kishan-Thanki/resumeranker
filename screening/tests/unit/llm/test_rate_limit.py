from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from screening.llm import rate_limit


class FakeRateLimitError(Exception):
    def __init__(self, retry_after: str | None = None) -> None:
        super().__init__("Rate limited")
        headers = {"retry-after": retry_after} if retry_after is not None else {}
        self.response = SimpleNamespace(headers=headers)


@pytest.fixture(autouse=True)
def fake_rate_limit_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        rate_limit,
        "RateLimitError",
        FakeRateLimitError,
    )


@pytest.mark.asyncio
async def test_succeeds_without_retry(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sleep = AsyncMock()
    monkeypatch.setattr(rate_limit.asyncio, "sleep", sleep)

    operation = AsyncMock(return_value="success")

    assert await rate_limit.retry_rate_limit(operation) == "success"

    operation.assert_awaited_once()
    sleep.assert_not_awaited()


@pytest.mark.asyncio
async def test_retries_using_exponential_backoff(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sleep = AsyncMock()
    monkeypatch.setattr(rate_limit.asyncio, "sleep", sleep)

    operation = AsyncMock(
        side_effect=[
            FakeRateLimitError(),
            FakeRateLimitError(),
            "success",
        ]
    )

    assert await rate_limit.retry_rate_limit(operation) == "success"

    assert operation.await_count == 3
    assert [call.args[0] for call in sleep.await_args_list] == [
        5.0,
        10.0,
    ]


@pytest.mark.asyncio
async def test_respects_retry_after_header(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sleep = AsyncMock()
    monkeypatch.setattr(rate_limit.asyncio, "sleep", sleep)

    operation = AsyncMock(
        side_effect=[
            FakeRateLimitError("1.25"),
            "success",
        ]
    )

    assert await rate_limit.retry_rate_limit(operation) == "success"
    sleep.assert_awaited_once_with(1.25)


@pytest.mark.asyncio
async def test_rejects_retry_after_exceeding_max_delay(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sleep = AsyncMock()
    monkeypatch.setattr(rate_limit.asyncio, "sleep", sleep)

    operation = AsyncMock(
        side_effect=[
            FakeRateLimitError("120"),
            "success",
        ]
    )

    with pytest.raises(FakeRateLimitError):
        await rate_limit.retry_rate_limit(operation)

    operation.assert_awaited_once()
    sleep.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("value", ["invalid", "-1", "nan", "inf"])
async def test_invalid_retry_after_uses_backoff(
    monkeypatch: pytest.MonkeyPatch,
    value: str,
) -> None:
    sleep = AsyncMock()
    monkeypatch.setattr(rate_limit.asyncio, "sleep", sleep)

    operation = AsyncMock(
        side_effect=[
            FakeRateLimitError(value),
            "success",
        ]
    )

    assert await rate_limit.retry_rate_limit(operation) == "success"
    sleep.assert_awaited_once_with(5.0)


@pytest.mark.asyncio
async def test_exhausted_retries_propagate_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sleep = AsyncMock()
    monkeypatch.setattr(rate_limit.asyncio, "sleep", sleep)

    operation = AsyncMock(side_effect=FakeRateLimitError())

    with pytest.raises(FakeRateLimitError):
        await rate_limit.retry_rate_limit(operation)

    assert operation.await_count == 3
    assert sleep.await_count == 2


@pytest.mark.asyncio
async def test_other_errors_are_not_retried(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sleep = AsyncMock()
    monkeypatch.setattr(rate_limit.asyncio, "sleep", sleep)

    operation = AsyncMock(side_effect=ValueError("Invalid request"))

    with pytest.raises(ValueError, match="Invalid request"):
        await rate_limit.retry_rate_limit(operation)

    operation.assert_awaited_once()
    sleep.assert_not_awaited()


def test_retry_after_without_response_headers() -> None:
    from typing import cast

    from litellm import RateLimitError

    error = FakeRateLimitError()
    error.response = None  # type: ignore[assignment]

    assert rate_limit._retry_after_seconds(cast(RateLimitError, error)) is None
