from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ConnectionConfig:
    host: str
    port: int
    timeout_seconds: float

    @property
    def address(self) -> str:
        return f"{self.host}:{self.port}"


def parse_int_env(name: str, default: int) -> int:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default

    try:
        return int(raw)
    except ValueError:
        return default


def parse_float_env(name: str, default: float) -> float:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default

    try:
        value = float(raw)
    except ValueError:
        return default

    return value if value > 0 else default


def parse_bool_env(name: str, default: bool) -> bool:
    raw = os.getenv(name, "").strip().lower()
    if not raw:
        return default

    return raw in {"1", "true", "yes", "on"}


def load_default_connection() -> ConnectionConfig:
    host = os.getenv("ANALYSIS_GRPC_HOST", "localhost").strip() or "localhost"
    port = parse_int_env("ANALYSIS_GRPC_PORT", 50051)
    timeout_seconds = parse_float_env("ANALYSIS_GRPC_TIMEOUT_SECONDS", 180.0)

    return ConnectionConfig(
        host=host,
        port=port,
        timeout_seconds=timeout_seconds,
    )
