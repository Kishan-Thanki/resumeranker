
# =============================================================================
# AI-ASSISTED TEST FILE
# Generated with AI coding assistance.
# Do not modify directly. Update the corresponding test-generation instructions
# and regenerate this file when changes are required.
# =============================================================================

from __future__ import annotations

import json
import logging

import pytest
from pydantic import BaseModel

from screening.observability import logging as logging_module
from screening.observability.request_context import request_id_var


@pytest.fixture
def screening_logger():
    application_logger = logging.getLogger("screening")

    original_handlers = application_logger.handlers[:]
    original_level = application_logger.level
    original_propagate = application_logger.propagate

    for handler in original_handlers:
        application_logger.removeHandler(handler)

    yield application_logger

    for handler in application_logger.handlers[:]:
        application_logger.removeHandler(handler)

        if handler not in original_handlers:
            handler.close()

    for handler in original_handlers:
        application_logger.addHandler(handler)

    application_logger.setLevel(original_level)
    application_logger.propagate = original_propagate


def get_test_logger() -> logging.Logger:
    return logging.getLogger("screening.tests.observability")


def get_json_output(capsys) -> dict[str, object]:
    output = capsys.readouterr().err.strip()

    assert output

    return json.loads(output)


def test_setup_logging_uses_default_configuration(
    monkeypatch,
    screening_logger,
) -> None:
    monkeypatch.delenv("LOG_LEVEL", raising=False)

    logging_module.setup_logging()

    assert screening_logger.level == logging.INFO
    assert screening_logger.propagate is False
    assert len(screening_logger.handlers) == 1

    handler = screening_logger.handlers[0]

    assert isinstance(handler.formatter, logging_module.JSONFormatter)
    assert handler.level == logging.INFO


@pytest.mark.parametrize(
    ("level_name", "expected_level"),
    [
        ("DEBUG", logging.DEBUG),
        ("INFO", logging.INFO),
        ("WARNING", logging.WARNING),
        ("ERROR", logging.ERROR),
        ("CRITICAL", logging.CRITICAL),
    ],
)
def test_setup_logging_supports_all_log_levels(
    monkeypatch,
    screening_logger,
    level_name: str,
    expected_level: int,
) -> None:
    monkeypatch.setenv("LOG_LEVEL", level_name)

    logging_module.setup_logging()

    assert screening_logger.level == expected_level
    assert screening_logger.handlers[0].level == expected_level


@pytest.mark.parametrize(
    "level_name",
    [
        "debug",
        "Info",
        " WARNING ",
        "error",
        "critical",
    ],
)
def test_setup_logging_normalizes_log_level(
    monkeypatch,
    screening_logger,
    level_name: str,
) -> None:
    monkeypatch.setenv("LOG_LEVEL", level_name)

    logging_module.setup_logging()

    assert screening_logger.level == logging._nameToLevel[
        level_name.strip().upper()
    ]


@pytest.mark.parametrize("level_name", ["", "   "])
def test_setup_logging_defaults_empty_level_to_info(
    monkeypatch,
    screening_logger,
    level_name: str,
) -> None:
    monkeypatch.setenv("LOG_LEVEL", level_name)

    logging_module.setup_logging()

    assert screening_logger.level == logging.INFO


@pytest.mark.parametrize(
    "level_name",
    [
        "TRACE",
        "VERBOSE",
        "INVALID",
        "10",
        "NONE",
    ],
)
def test_setup_logging_rejects_invalid_level(
    monkeypatch,
    screening_logger,
    level_name: str,
) -> None:
    monkeypatch.setenv("LOG_LEVEL", level_name)

    with pytest.raises(ValueError, match="Invalid LOG_LEVEL"):
        logging_module.setup_logging()

    assert not screening_logger.handlers


def test_setup_logging_respects_service_name_and_ignores_debug_variable(
    monkeypatch,
    screening_logger,
    capsys,
) -> None:
    monkeypatch.setenv("DEBUG", "true")
    monkeypatch.setenv("SERVICE_NAME", "another-service")
    monkeypatch.delenv("LOG_LEVEL", raising=False)

    logging_module.setup_logging()

    assert screening_logger.level == logging.INFO

    get_test_logger().info("Service started")

    output = get_json_output(capsys)

    assert output["service"] == "another-service"
    assert output["level"] == "INFO"


def test_repeated_setup_reuses_existing_handler(
    monkeypatch,
    screening_logger,
    capsys,
) -> None:
    monkeypatch.setenv("LOG_LEVEL", "INFO")

    logging_module.setup_logging()

    original_handlers = screening_logger.handlers[:]

    logging_module.setup_logging()

    assert screening_logger.handlers == original_handlers

    get_test_logger().info("Single log message")

    output = capsys.readouterr().err.strip().splitlines()

    assert len(output) == 1
    assert json.loads(output[0])["message"] == "Single log message"


def test_setup_preserves_existing_handlers(
    screening_logger,
    monkeypatch,
) -> None:
    existing_handler = logging.StreamHandler()
    screening_logger.addHandler(existing_handler)

    monkeypatch.setenv("LOG_LEVEL", "INFO")

    logging_module.setup_logging()

    assert existing_handler in screening_logger.handlers
    assert len(screening_logger.handlers) == 2


def test_json_formatter_includes_standard_fields(
    screening_logger,
    capsys,
) -> None:
    logging_module.setup_logging()

    get_test_logger().info(
        "Analysis completed",
        extra={"request_count": 3},
    )

    output = get_json_output(capsys)

    assert output["level"] == "INFO"
    assert output["message"] == "Analysis completed"
    assert output["logger"] == "screening.tests.observability"
    assert output["service"] == "screening"

    assert output["attributes"] == {
        "request_count": 3,
    }

    assert isinstance(output["timestamp"], str)
    assert str(output["timestamp"]).endswith("Z")


def test_json_formatter_omits_empty_attributes(
    screening_logger,
    capsys,
) -> None:
    logging_module.setup_logging()

    get_test_logger().info("Background operation")

    output = get_json_output(capsys)

    assert "attributes" not in output


def test_json_formatter_includes_request_id(
    screening_logger,
    capsys,
) -> None:
    logging_module.setup_logging()

    token = request_id_var.set("request-123")

    try:
        get_test_logger().info("Processing request")
    finally:
        request_id_var.reset(token)

    output = get_json_output(capsys)

    assert output["request_id"] == "request-123"


def test_json_formatter_omits_empty_request_id(
    screening_logger,
    capsys,
) -> None:
    logging_module.setup_logging()

    token = request_id_var.set("")

    try:
        get_test_logger().info("Background operation")
    finally:
        request_id_var.reset(token)

    output = get_json_output(capsys)

    assert "request_id" not in output


def test_json_formatter_preserves_unicode(
    screening_logger,
    capsys,
) -> None:
    logging_module.setup_logging()

    get_test_logger().info("Résumé analysis completed")

    output = capsys.readouterr().err.strip()

    assert "Résumé analysis completed" in output
    assert json.loads(output)["message"] == "Résumé analysis completed"


def test_json_formatter_does_not_expose_pydantic_contents(
    screening_logger,
    capsys,
) -> None:
    class SampleModel(BaseModel):
        name: str
        count: int

    logging_module.setup_logging()

    get_test_logger().info(
        "Model received",
        extra={
            "payload": SampleModel(
                name="private-resume-data",
                count=2,
            ),
        },
    )

    output = get_json_output(capsys)

    assert output["attributes"] == {
        "payload": "<SampleModel>",
    }


def test_json_formatter_falls_back_for_unknown_objects(
    screening_logger,
    capsys,
) -> None:
    logging_module.setup_logging()

    get_test_logger().info(
        "Object received",
        extra={"payload": object()},
    )

    output = get_json_output(capsys)

    assert output["attributes"] == {
        "payload": "<object>",
    }


def test_json_formatter_includes_exception_traceback(
    screening_logger,
    capsys,
) -> None:
    logging_module.setup_logging()

    try:
        raise ValueError("Example processing failure")
    except ValueError:
        get_test_logger().exception("Analysis failed")

    output = get_json_output(capsys)

    exception = output["exception"]

    assert isinstance(exception, str)
    assert "ValueError" in exception
    assert "Example processing failure" in exception


def test_json_formatter_includes_stack_information(
    screening_logger,
    capsys,
) -> None:
    logging_module.setup_logging()

    get_test_logger().info(
        "Stack inspection",
        stack_info=True,
    )

    output = get_json_output(capsys)

    stack_info = output["stack_info"]

    assert isinstance(stack_info, str)
    assert "Stack" in stack_info
