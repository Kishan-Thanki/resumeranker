from __future__ import annotations

import os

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

    max_tokens: int | None = Field(
        default=None,
        gt=0,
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
        "LLM_TIMEOUT_SECONDS": "timeout_seconds",
        "LLM_MAX_RETRIES": "max_retries",
        "LLM_MAX_TOKENS": "max_tokens",
    }

    for environment_name, field_name in environment_mapping.items():
        value = os.getenv(environment_name)

        if value is None or not value.strip():
            continue

        values[field_name] = value

    return LLMConfig.model_validate(values)
