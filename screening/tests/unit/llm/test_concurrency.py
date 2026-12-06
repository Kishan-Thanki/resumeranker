"""Verify shared LLM concurrency limits without external API calls."""

from __future__ import annotations

import asyncio
from unittest.mock import Mock

import instructor
import pytest
from pydantic import BaseModel, ValidationError

import screening.llm.client as client_module
from screening.llm.client import LiteLLMClient
from screening.llm.config import LLMConfig, load


class ExampleResponse(BaseModel):
    answer: str


def _client(
    monkeypatch: pytest.MonkeyPatch,
    concurrency: int,
) -> LiteLLMClient:
    monkeypatch.setattr(
        client_module.strategy,
        "resolve_client_strategy",
        Mock(return_value=(instructor.Mode.JSON_SCHEMA, None)),
    )
    monkeypatch.setattr(
        client_module.instructor,
        "from_litellm",
        Mock(return_value=object()),
    )

    return LiteLLMClient(
        LLMConfig.model_validate(
            {
                "model": "openai/test",
                "api_key": "test-key",
                "structured_output_mode": "json_schema",
                "max_concurrent_requests": concurrency,
            }
        )
    )


async def _request(client: LiteLLMClient) -> ExampleResponse:
    return await client.generate_structured(
        system_prompt="System",
        user_prompt="User",
        response_model=ExampleResponse,
    )


@pytest.mark.asyncio
async def test_single_slot_serializes_requests(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client = _client(monkeypatch, 1)
    first_started = asyncio.Event()
    release = asyncio.Event()
    active = 0
    peak_active = 0

    async def generate(**kwargs: object) -> ExampleResponse:
        nonlocal active, peak_active
        active += 1
        peak_active = max(peak_active, active)
        first_started.set()
        try:
            await release.wait()
            return ExampleResponse(answer="ok")
        finally:
            active -= 1

    monkeypatch.setattr(client, "_generate_unlimited", generate)

    first = asyncio.create_task(_request(client))
    second: asyncio.Task[ExampleResponse] | None = None

    try:
        await asyncio.wait_for(first_started.wait(), timeout=2)
        second = asyncio.create_task(_request(client))
        await asyncio.sleep(0)

        assert peak_active == 1

        release.set()
        results = await asyncio.gather(first, second)

        assert len(results) == 2
        assert peak_active == 1
    finally:
        release.set()
        first.cancel()
        if second is not None:
            second.cancel()
        await asyncio.gather(
            first,
            *([second] if second is not None else []),
            return_exceptions=True,
        )


@pytest.mark.asyncio
async def test_two_slots_allow_parallel_requests(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client = _client(monkeypatch, 2)
    release = asyncio.Event()
    both_started = asyncio.Event()
    active = 0
    peak_active = 0

    async def generate(**kwargs: object) -> ExampleResponse:
        nonlocal active, peak_active
        active += 1
        peak_active = max(peak_active, active)

        if active == 2:
            both_started.set()

        try:
            await release.wait()
            return ExampleResponse(answer="ok")
        finally:
            active -= 1

    monkeypatch.setattr(client, "_generate_unlimited", generate)

    tasks = [asyncio.create_task(_request(client)) for _ in range(2)]

    try:
        await asyncio.wait_for(both_started.wait(), timeout=2)
        assert peak_active == 2
    finally:
        release.set()
        await asyncio.gather(*tasks, return_exceptions=True)


@pytest.mark.parametrize("value", [0, -1, 11])
def test_invalid_concurrency_configuration(value: int) -> None:
    with pytest.raises(ValidationError):
        LLMConfig.model_validate(
            {
                "model": "openai/test",
                "api_key": "test-key",
                "max_concurrent_requests": value,
            }
        )


def test_default_concurrency_is_one() -> None:
    config = LLMConfig.model_validate(
        {
            "model": "openai/test",
            "api_key": "test-key",
        }
    )

    assert config.max_concurrent_requests == 1


def test_concurrency_setting_from_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("LLM_MODEL", "openai/test")
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setenv("LLM_MAX_CONCURRENT_REQUESTS", "2")

    assert load().max_concurrent_requests == 2
