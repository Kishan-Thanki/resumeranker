from __future__ import annotations

import asyncio
import logging
from typing import Any, cast

import instructor
from litellm import acompletion
from pydantic import BaseModel, ValidationError

from screening.common.validation import require_non_empty_prompt_str
from screening.llm import strategy
from screening.llm.config import LLMConfig
from screening.llm.interfaces import ResponseT
from screening.llm.rate_limit import retry_rate_limit
from screening.llm.strict_schema import build_strict_json_schema

logger = logging.getLogger(__name__)


class LiteLLMClient:
    """Generate Pydantic-validated responses using LiteLLM."""

    def __init__(self, config: LLMConfig) -> None:
        self._config = config
        self._request_semaphore = asyncio.Semaphore(config.max_concurrent_requests)
        self._strict_json_schema = config.structured_output_mode == "strict_json_schema"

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

        self._client: Any | None = None

        if not self._strict_json_schema:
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

        async with self._request_semaphore:
            return await self._generate_unlimited(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                response_model=response_model,
            )

    async def _generate_unlimited(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: type[ResponseT],
    ) -> ResponseT:
        """Dispatch generation after acquiring the concurrency slot."""
        if self._strict_json_schema:
            return await self._generate_with_strict_schema(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                response_model=response_model,
            )

        if self._client is None:
            raise RuntimeError("The Instructor client is not initialized.")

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

        instructor_client = self._client

        result = await retry_rate_limit(
            lambda: instructor_client.chat.completions.create(**request_options),
            max_retries=self._config.rate_limit_max_retries,
            initial_delay_seconds=self._config.rate_limit_initial_delay_seconds,
            max_delay_seconds=self._config.rate_limit_max_delay_seconds,
        )

        return cast(ResponseT, result)

    async def _generate_with_strict_schema(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: type[ResponseT],
    ) -> ResponseT:
        """Generate with provider-enforced schema and local Pydantic checks."""

        messages: list[dict[str, str]] = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        request_options: dict[str, Any] = {
            "model": self._config.model,
            "messages": messages,
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": response_model.__name__.lstrip("_").lower(),
                    "strict": True,
                    "schema": build_strict_json_schema(response_model),
                },
            },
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

        attempt = 0

        while True:
            response = await retry_rate_limit(
                lambda: acompletion(**request_options),
                max_retries=self._config.rate_limit_max_retries,
                initial_delay_seconds=self._config.rate_limit_initial_delay_seconds,
                max_delay_seconds=self._config.rate_limit_max_delay_seconds,
            )
            content = response.choices[0].message.content

            if not isinstance(content, str) or not content.strip():
                raise RuntimeError("The LLM returned an empty structured response.")

            try:
                return cast(
                    ResponseT,
                    response_model.model_validate_json(content),
                )
            except ValidationError as exc:
                if attempt >= self._config.max_retries:
                    raise

                validation_details = [
                    {
                        "location": ".".join(str(part) for part in error["loc"]),
                        "type": error["type"],
                        "message": error["msg"],
                    }
                    for error in exc.errors(include_input=False)
                ]

                logger.warning(
                    "Strict-schema response failed local validation; retrying",
                    extra={
                        "attempt": attempt + 1,
                        "validation_error_count": len(validation_details),
                    },
                )

                messages.extend(
                    [
                        {"role": "assistant", "content": content},
                        {
                            "role": "user",
                            "content": (
                                "The previous JSON did not satisfy the "
                                "application's Pydantic validation rules. "
                                "Correct the listed issues and return the "
                                "complete JSON object again. Validation "
                                f"errors: {validation_details!r}"
                            ),
                        },
                    ]
                )
                attempt += 1
