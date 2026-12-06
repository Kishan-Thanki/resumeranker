from __future__ import annotations

import os
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    SecretStr,
    field_validator,
)


class LLMConfig(BaseModel):
    """Configuration for provider-independent structured LLM generation."""

    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
        str_strip_whitespace=True,
        validate_default=True,
    )

    model: str = Field(
        min_length=1,
        description="LiteLLM provider/model identifier.",
    )

    api_key: SecretStr = Field(
        min_length=1,
        description="API key used to authenticate with the LLM provider.",
    )

    api_base: str | None = Field(
        default=None,
        min_length=1,
        description="Custom API endpoint when required by the provider.",
    )

    structured_output_mode: Literal[
        "auto",
        "json_schema",
        "tools",
        "json",
        "strict_json_schema",
    ] = Field(
        default="auto",
        description="Structured-output strategy used by Instructor.",
    )

    timeout_seconds: float = Field(
        default=90.0,
        gt=0,
        allow_inf_nan=False,
    )

    max_retries: int = Field(
        default=2,
        ge=0,
        le=5,
    )

    max_concurrent_requests: int = Field(
        default=1,
        ge=1,
        le=10,
    )

    rate_limit_max_retries: int = Field(
        default=2,
        ge=0,
        le=5,
    )

    rate_limit_initial_delay_seconds: float = Field(
        default=5.0,
        gt=0,
        allow_inf_nan=False,
    )

    rate_limit_max_delay_seconds: float = Field(
        default=30.0,
        gt=0,
        allow_inf_nan=False,
    )

    max_tokens: int | None = Field(
        default=None,
        gt=0,
    )

    temperature: float | None = Field(
        default=None,
        ge=0,
        le=2,
        allow_inf_nan=False,
    )

    top_p: float | None = Field(
        default=None,
        ge=0,
        le=1,
        allow_inf_nan=False,
    )

    reasoning_effort: str | None = Field(
        default=None,
        min_length=1,
    )

    @field_validator("api_key")
    @classmethod
    def validate_api_key(cls, value: SecretStr) -> SecretStr:
        key = value.get_secret_value().strip()

        if not key:
            raise ValueError("API key cannot be empty.")

        return SecretStr(key)


def load() -> LLMConfig:
    """Load and validate required LLM configuration from environment."""

    values: dict[str, object] = {}

    environment_mapping = {
        "LLM_MODEL": "model",
        "LLM_API_KEY": "api_key",
        "LLM_API_BASE": "api_base",
        "LLM_STRUCTURED_OUTPUT_MODE": "structured_output_mode",
        "LLM_TIMEOUT_SECONDS": "timeout_seconds",
        "LLM_MAX_RETRIES": "max_retries",
        "LLM_MAX_CONCURRENT_REQUESTS": "max_concurrent_requests",
        "LLM_RATE_LIMIT_MAX_RETRIES": "rate_limit_max_retries",
        "LLM_RATE_LIMIT_INITIAL_DELAY_SECONDS": "rate_limit_initial_delay_seconds",
        "LLM_RATE_LIMIT_MAX_DELAY_SECONDS": "rate_limit_max_delay_seconds",
        "LLM_MAX_TOKENS": "max_tokens",
        "LLM_TEMPERATURE": "temperature",
        "LLM_TOP_P": "top_p",
        "LLM_REASONING_EFFORT": "reasoning_effort",
    }

    for environment_name, field_name in environment_mapping.items():
        value = os.getenv(environment_name)

        if value is None or not value.strip():
            continue

        values[field_name] = value

    return LLMConfig.model_validate(values)
