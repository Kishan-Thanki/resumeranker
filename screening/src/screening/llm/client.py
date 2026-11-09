from __future__ import annotations

from typing import Any, cast

import instructor
from litellm import acompletion
from pydantic import BaseModel

from screening.llm.config import LLMConfig
from screening.llm.interfaces import ResponseT


class LiteLLMClient:
    """Generate Pydantic-validated responses using Instructor and LiteLLM."""

    def __init__(self, config: LLMConfig) -> None:
        self._config = config
        self._client = instructor.from_litellm(acompletion)

    async def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: type[ResponseT],
    ) -> ResponseT:
        """Generate and validate a structured LLM response."""

        if not isinstance(system_prompt, str) or not system_prompt.strip():
            raise ValueError("System prompt cannot be empty.")

        if not isinstance(user_prompt, str) or not user_prompt.strip():
            raise ValueError("User prompt cannot be empty.")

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

        if self._config.max_tokens is not None:
            request_options["max_tokens"] = self._config.max_tokens

        result = await self._client.chat.completions.create(
            **request_options,
        )

        return cast(ResponseT, result)
