# =============================================================================
# AI-ASSISTED TEST FILE
# Generated with AI coding assistance.
# Do not modify directly. Update the corresponding test-generation instructions
# and regenerate this file when changes are required.
# =============================================================================

from __future__ import annotations

import pytest
from pydantic import ValidationError

from screening.grpc.config import GrpcServerConfig, load


def test_default_configuration(monkeypatch) -> None:
    monkeypatch.delenv("GRPC_PORT", raising=False)
    monkeypatch.delenv("GRPC_SHUTDOWN_GRACE_SECONDS", raising=False)

    config = load()

    assert config.port == 50051
    assert config.max_receive_message_bytes == 21 * 1024 * 1024
    assert config.max_send_message_bytes == 16 * 1024 * 1024
    assert config.shutdown_grace_seconds == 30.0


def test_loads_environment_overrides(monkeypatch) -> None:
    monkeypatch.setenv("GRPC_PORT", "50052")
    monkeypatch.setenv("GRPC_SHUTDOWN_GRACE_SECONDS", "12.5")

    config = load()

    assert config.port == 50052
    assert config.shutdown_grace_seconds == 12.5


@pytest.mark.parametrize("port", ["0", "1", "50051", "65535"])
def test_accepts_valid_port_boundaries(monkeypatch, port: str) -> None:
    monkeypatch.setenv("GRPC_PORT", port)

    config = load()

    assert config.port == int(port)


@pytest.mark.parametrize(
    "port",
    [
        "-1",
        "65536",
        "invalid",
        "",
    ],
)
def test_rejects_invalid_port(monkeypatch, port: str) -> None:
    monkeypatch.setenv("GRPC_PORT", port)

    with pytest.raises(ValidationError):
        load()


@pytest.mark.parametrize(
    "grace",
    [
        "0",
        "0.0",
        "1",
        "30",
        "120.5",
    ],
)
def test_accepts_valid_shutdown_grace(monkeypatch, grace: str) -> None:
    monkeypatch.setenv("GRPC_SHUTDOWN_GRACE_SECONDS", grace)

    config = load()

    assert config.shutdown_grace_seconds == float(grace)


@pytest.mark.parametrize(
    "grace",
    [
        "-1",
        "-0.1",
        "nan",
        "inf",
        "-inf",
        "invalid",
        "",
    ],
)
def test_rejects_invalid_shutdown_grace(monkeypatch, grace: str) -> None:
    monkeypatch.setenv("GRPC_SHUTDOWN_GRACE_SECONDS", grace)

    with pytest.raises(ValidationError):
        load()


@pytest.mark.parametrize(
    "field",
    [
        "max_receive_message_bytes",
        "max_send_message_bytes",
    ],
)
def test_rejects_non_positive_message_limits(field: str) -> None:
    with pytest.raises(ValidationError):
        GrpcServerConfig(**{field: 0})


@pytest.mark.parametrize(
    "grace",
    [
        float("nan"),
        float("inf"),
        float("-inf"),
    ],
)
def test_rejects_non_finite_shutdown_grace(grace: float) -> None:
    with pytest.raises(ValidationError):
        GrpcServerConfig(shutdown_grace_seconds=grace)


def test_configuration_is_immutable() -> None:
    config = GrpcServerConfig()

    with pytest.raises(ValidationError):
        config.port = 50052


def test_rejects_unexpected_configuration_fields() -> None:
    with pytest.raises(ValidationError):
        GrpcServerConfig.model_validate({"unexpected_option": True})


def test_ignores_unsupported_environment_variables(monkeypatch) -> None:
    monkeypatch.setenv("PORT", "60000")
    monkeypatch.setenv("GRPC_MAX_RECEIVE_MESSAGE_BYTES", "1000")
    monkeypatch.setenv("GRPC_MAX_SEND_MESSAGE_BYTES", "2000")

    config = load()

    assert config.port == 50051
    assert config.max_receive_message_bytes == 21 * 1024 * 1024
    assert config.max_send_message_bytes == 16 * 1024 * 1024
