from __future__ import annotations

import pytest

from screening.llm import strategy
from screening.llm.config import LLMConfig
from tests.unit.llm.test_strategy import _make_config


def test_resolve_client_strategy_wraps_provider_resolution_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    error = ValueError("Unknown model")

    def fail_resolution(config: LLMConfig) -> str:
        raise error

    monkeypatch.setattr(
        strategy,
        "_resolve_provider",
        fail_resolution,
    )

    with pytest.raises(
        strategy.LLMStrategyError,
        match="Unable to resolve model provider",
    ) as exc_info:
        strategy.resolve_client_strategy(_make_config())

    assert exc_info.value.__cause__ is error
