from __future__ import annotations

import json
import logging
import sys

import pytest

from console.observability import logging as app_logging
from console.observability.request_context import request_id_var


@pytest.fixture
def isolated_logger():
    logger = logging.getLogger(app_logging._APPLICATION_LOGGER_NAME)

    original_handlers = logger.handlers[:]
    original_level = logger.level
    original_propagate = logger.propagate

    for handler in original_handlers:
        logger.removeHandler(handler)

    yield logger

    for handler in logger.handlers[:]:
        logger.removeHandler(handler)
        if handler not in original_handlers:
            handler.close()

    for handler in original_handlers:
        logger.addHandler(handler)

    logger.setLevel(original_level)
    logger.propagate = original_propagate


def test_get_service_name_default(monkeypatch) -> None:
    monkeypatch.delenv("SERVICE_NAME", raising=False)

    assert app_logging._get_service_name() == "console"


def test_get_service_name_custom(monkeypatch) -> None:
    monkeypatch.setenv("SERVICE_NAME", "console-worker")

    assert app_logging._get_service_name() == "console-worker"


def test_get_service_name_empty_uses_default(monkeypatch) -> None:
    monkeypatch.setenv("SERVICE_NAME", "   ")

    assert app_logging._get_service_name() == "console"


@pytest.mark.parametrize(
    ("level_name", "expected"),
    [
        ("DEBUG", logging.DEBUG),
        ("INFO", logging.INFO),
        ("WARNING", logging.WARNING),
        ("ERROR", logging.ERROR),
        ("CRITICAL", logging.CRITICAL),
        ("debug", logging.DEBUG),
        (" info ", logging.INFO),
    ],
)
def test_get_log_level(
    monkeypatch,
    level_name: str,
    expected: int,
) -> None:
    monkeypatch.setenv("LOG_LEVEL", level_name)

    assert app_logging._get_log_level() == expected


@pytest.mark.parametrize("level_name", ["INVALID", "TRACE"])
def test_get_log_level_rejects_invalid_value(
    monkeypatch,
    level_name: str,
) -> None:
    monkeypatch.setenv("LOG_LEVEL", level_name)

    with pytest.raises(ValueError, match="Invalid LOG_LEVEL"):
        app_logging._get_log_level()


def test_get_log_level_empty_uses_default(monkeypatch) -> None:
    monkeypatch.setenv("LOG_LEVEL", "   ")

    assert app_logging._get_log_level() == logging.INFO


def test_json_default() -> None:
    assert app_logging._json_default(object()) == "<object>"


def test_json_formatter_basic_record(monkeypatch) -> None:
    monkeypatch.setenv("SERVICE_NAME", "console-test")

    formatter = app_logging.JSONFormatter()

    record = logging.LogRecord(
        name="console.analysis",
        level=logging.INFO,
        pathname=__file__,
        lineno=10,
        msg="Analysis completed",
        args=(),
        exc_info=None,
    )

    result = json.loads(formatter.format(record))

    assert result["level"] == "INFO"
    assert result["message"] == "Analysis completed"
    assert result["logger"] == "console.analysis"
    assert result["service"] == "console-test"
    assert result["timestamp"].endswith("Z")
    assert "request_id" not in result


def test_json_formatter_includes_request_id() -> None:
    formatter = app_logging.JSONFormatter()
    token = request_id_var.set("request-123")

    try:
        record = logging.LogRecord(
            name="console.workflow",
            level=logging.INFO,
            pathname=__file__,
            lineno=20,
            msg="Workflow started",
            args=(),
            exc_info=None,
        )

        result = json.loads(formatter.format(record))

        assert result["request_id"] == "request-123"
    finally:
        request_id_var.reset(token)


def test_json_formatter_includes_custom_attributes() -> None:
    formatter = app_logging.JSONFormatter()

    record = logging.LogRecord(
        name="console.workflow",
        level=logging.INFO,
        pathname=__file__,
        lineno=30,
        msg="Request completed",
        args=(),
        exc_info=None,
    )
    record.operation = "analysis"
    record.elapsed_seconds = 1.5

    result = json.loads(formatter.format(record))

    assert result["attributes"] == {
        "operation": "analysis",
        "elapsed_seconds": 1.5,
    }


def test_json_formatter_includes_exception_and_stack_info() -> None:
    formatter = app_logging.JSONFormatter()

    try:
        raise ValueError("Test exception")
    except ValueError:
        exception_info = sys.exc_info()

    record = logging.LogRecord(
        name="console",
        level=logging.ERROR,
        pathname=__file__,
        lineno=40,
        msg="Unexpected failure",
        args=(),
        exc_info=exception_info,
    )
    record.stack_info = "Test stack information"

    result = json.loads(formatter.format(record))

    assert "ValueError: Test exception" in result["exception"]
    assert result["stack_info"] == "Test stack information"


def test_setup_logging_creates_handler(
    monkeypatch,
    isolated_logger,
) -> None:
    monkeypatch.setenv("LOG_LEVEL", "DEBUG")

    app_logging.setup_logging()

    assert isolated_logger.level == logging.DEBUG
    assert isolated_logger.propagate is False
    assert len(isolated_logger.handlers) == 1

    handler = isolated_logger.handlers[0]

    assert isinstance(handler, app_logging._ConsoleStreamHandler)
    assert handler.level == logging.DEBUG
    assert isinstance(handler.formatter, app_logging.JSONFormatter)


def test_setup_logging_does_not_duplicate_handlers(
    monkeypatch,
    isolated_logger,
) -> None:
    monkeypatch.setenv("LOG_LEVEL", "INFO")

    app_logging.setup_logging()
    original_handler = isolated_logger.handlers[0]

    app_logging.setup_logging()

    assert len(isolated_logger.handlers) == 1
    assert isolated_logger.handlers[0] is original_handler


def test_setup_logging_reconfigures_existing_handler(
    monkeypatch,
    isolated_logger,
) -> None:
    existing_handler = app_logging._ConsoleStreamHandler()
    isolated_logger.addHandler(existing_handler)

    monkeypatch.setenv("LOG_LEVEL", "ERROR")

    app_logging.setup_logging()

    assert len(isolated_logger.handlers) == 1
    assert existing_handler.level == logging.ERROR
    assert isolated_logger.level == logging.ERROR
    assert isinstance(existing_handler.formatter, app_logging.JSONFormatter)


def test_formatter_serializes_unknown_attribute() -> None:
    formatter = app_logging.JSONFormatter()

    record = logging.LogRecord(
        name="console",
        level=logging.INFO,
        pathname=__file__,
        lineno=50,
        msg="Custom object",
        args=(),
        exc_info=None,
    )
    record.custom_object = object()

    result = json.loads(formatter.format(record))

    assert result["attributes"]["custom_object"] == "<object>"
