from __future__ import annotations

from typing import Any, cast

import instructor
from litellm import acompletion
from pydantic import BaseModel

from screening.common.validation import require_non_empty_prompt_str
from screening.llm import strategy
from screening.llm.config import LLMConfig
from screening.llm.interfaces import ResponseT


class LiteLLMClient:
    """Generate Pydantic-validated responses using Instructor and LiteLLM."""

    def __init__(self, config: LLMConfig) -> None:
        self._config = config
        mode, supported_parameters = strategy.resolve_client_strategy(config)

        configured_parameters = {
            "max_tokens": config.max_tokens,
            "temperature": config.temperature,
            "top_p": config.top_p,
            "reasoning_effort": config.reasoning_effort,
        }

        if supported_parameters is not None:
            unsupported = [
                name
                for name, value in configured_parameters.items()
                if value is not None and name not in supported_parameters
            ]

            if unsupported:
                raise strategy.LLMStrategyError(
                    f"Model '{config.model}' does not support configured "
                    f"generation parameter(s): {', '.join(unsupported)}."
                )

        self._client = instructor.from_litellm(
            acompletion,
            mode=mode,
        )

    async def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: type[ResponseT],
    ) -> ResponseT:
        """Generate and validate a structured LLM response."""

        require_non_empty_prompt_str(system_prompt, "System prompt")
        require_non_empty_prompt_str(user_prompt, "User prompt")

        if not isinstance(response_model, type) or not issubclass(
            response_model,
            BaseModel,
        ):
            raise TypeError("Response model must be a Pydantic model.")

        request_options: dict[str, Any] = {
            "model": self._config.model,
            "messages": [
                {
                    "role": "system",
                    "content": system_prompt,
                },
                {
                    "role": "user",
                    "content": user_prompt,
                },
            ],
            "response_model": response_model,
            "max_retries": self._config.max_retries,
            "timeout": self._config.timeout_seconds,
            "api_key": self._config.api_key.get_secret_value(),
        }

        if self._config.api_base is not None:
            request_options["api_base"] = self._config.api_base

        for name in (
            "max_tokens",
            "temperature",
            "top_p",
            "reasoning_effort",
        ):
            value = getattr(self._config, name)

            if value is not None:
                request_options[name] = value

        result = await self._client.chat.completions.create(
            **request_options,
        )

        return cast(ResponseT, result)
