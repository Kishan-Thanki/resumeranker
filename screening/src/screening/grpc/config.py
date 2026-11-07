from __future__ import annotations

import os

from pydantic import BaseModel, ConfigDict, Field


class GrpcServerConfig(BaseModel):
    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
        validate_default=True,
    )

    port: int = Field(
        default=50051,
        ge=0,
        le=65535,
    )

    max_receive_message_bytes: int = Field(
        default=21 * 1024 * 1024,
        gt=0,
    )

    max_send_message_bytes: int = Field(
        default=16 * 1024 * 1024,
        gt=0,
    )

    shutdown_grace_seconds: float = Field(
        default=30.0,
        ge=0,
        allow_inf_nan=False,
    )


def load() -> GrpcServerConfig:
    values: dict[str, str] = {}

    port = os.getenv("GRPC_PORT")
    if port is not None:
        values["port"] = port

    shutdown_grace = os.getenv("GRPC_SHUTDOWN_GRACE_SECONDS")
    if shutdown_grace is not None:
        values["shutdown_grace_seconds"] = shutdown_grace

    return GrpcServerConfig.model_validate(values)
