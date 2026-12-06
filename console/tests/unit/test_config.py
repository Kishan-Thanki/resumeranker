from __future__ import annotations

import pytest

from console.config import (
    ConnectionConfig,
    load_default_connection,
    parse_bool_env,
    parse_float_env,
    parse_int_env,
)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("42", 42),
        ("-10", -10),
        ("invalid", 50051),
        ("", 50051),
    ],
)
def test_parse_int_env(
    monkeypatch,
    value: str,
    expected: int,
) -> None:
    monkeypatch.setenv("TEST_INTEGER", value)

    assert parse_int_env("TEST_INTEGER", 50051) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("12.5", 12.5),
        ("0", 30.0),
        ("-5", 30.0),
        ("invalid", 30.0),
        ("", 30.0),
    ],
)
def test_parse_float_env(
    monkeypatch,
    value: str,
    expected: float,
) -> None:
    monkeypatch.setenv("TEST_FLOAT", value)

    assert parse_float_env("TEST_FLOAT", 30.0) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("1", True),
        ("true", True),
        ("YES", True),
        ("on", True),
        ("0", False),
        ("false", False),
        ("invalid", False),
    ],
)
def test_parse_bool_env(
    monkeypatch,
    value: str,
    expected: bool,
) -> None:
    monkeypatch.setenv("TEST_BOOLEAN", value)

    assert parse_bool_env("TEST_BOOLEAN", False) is expected


def test_parse_bool_env_uses_default_when_unset(monkeypatch) -> None:
    monkeypatch.delenv("TEST_BOOLEAN", raising=False)

    assert parse_bool_env("TEST_BOOLEAN", True) is True
    assert parse_bool_env("TEST_BOOLEAN", False) is False


def test_load_default_connection(monkeypatch) -> None:
    for name in (
        "ANALYSIS_GRPC_HOST",
        "ANALYSIS_GRPC_PORT",
        "ANALYSIS_GRPC_TIMEOUT_SECONDS",
    ):
        monkeypatch.delenv(name, raising=False)

    config = load_default_connection()

    assert config == ConnectionConfig(
        host="localhost",
        port=50051,
        timeout_seconds=180.0,
    )


def test_load_connection_from_environment(monkeypatch) -> None:
    monkeypatch.setenv("ANALYSIS_GRPC_HOST", "screening")
    monkeypatch.setenv("ANALYSIS_GRPC_PORT", "50052")
    monkeypatch.setenv("ANALYSIS_GRPC_TIMEOUT_SECONDS", "120")

    config = load_default_connection()

    assert config == ConnectionConfig(
        host="screening",
        port=50052,
        timeout_seconds=120.0,
    )


def test_load_connection_uses_defaults_for_invalid_values(monkeypatch) -> None:
    monkeypatch.setenv("ANALYSIS_GRPC_HOST", " ")
    monkeypatch.setenv("ANALYSIS_GRPC_PORT", "invalid")
    monkeypatch.setenv("ANALYSIS_GRPC_TIMEOUT_SECONDS", "-1")

    config = load_default_connection()

    assert config.host == "localhost"
    assert config.port == 50051
    assert config.timeout_seconds == 180.0
