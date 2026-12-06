from __future__ import annotations

import json
import logging
import os
import traceback
from datetime import UTC, datetime

from console.observability.request_context import request_id_var

_APPLICATION_LOGGER_NAME = "console"
_DEFAULT_SERVICE_NAME = "console"

_LOG_LEVELS: dict[str, int] = {
    "DEBUG": logging.DEBUG,
    "INFO": logging.INFO,
    "WARNING": logging.WARNING,
    "ERROR": logging.ERROR,
    "CRITICAL": logging.CRITICAL,
}

_RESERVED_LOG_RECORD_FIELDS = frozenset(logging.makeLogRecord({}).__dict__)


def _get_service_name() -> str:
    """Read the configured service name."""

    return os.getenv("SERVICE_NAME", _DEFAULT_SERVICE_NAME).strip() or (
        _DEFAULT_SERVICE_NAME
    )


def _get_log_level() -> int:
    """Read and validate the configured logging level."""

    level_name = os.getenv("LOG_LEVEL", "INFO").strip().upper() or "INFO"

    if level_name not in _LOG_LEVELS:
        allowed_levels = ", ".join(_LOG_LEVELS)
        raise ValueError(
            f"Invalid LOG_LEVEL '{level_name}'. Expected one of: {allowed_levels}."
        )

    return _LOG_LEVELS[level_name]


def _json_default(value: object) -> str:
    """Provide a safe fallback for unsupported JSON values."""

    return f"<{type(value).__name__}>"


class JSONFormatter(logging.Formatter):
    """Format log records as structured JSON."""

    def __init__(self) -> None:
        super().__init__()
        self._service_name = _get_service_name()

    def format(self, record: logging.LogRecord) -> str:
        log_object: dict[str, object] = {
            "timestamp": (
                datetime.fromtimestamp(record.created, tz=UTC)
                .isoformat()
                .replace("+00:00", "Z")
            ),
            "level": record.levelname,
            "message": record.getMessage(),
            "logger": record.name,
            "service": self._service_name,
        }

        request_id = request_id_var.get()

        if request_id:
            log_object["request_id"] = request_id

        attributes = {
            key: value
            for key, value in record.__dict__.items()
            if key not in _RESERVED_LOG_RECORD_FIELDS
        }

        if attributes:
            log_object["attributes"] = attributes

        if record.exc_info:
            log_object["exception"] = "".join(
                traceback.format_exception(*record.exc_info)
            )

        if record.stack_info:
            log_object["stack_info"] = record.stack_info

        return json.dumps(
            log_object,
            ensure_ascii=False,
            default=_json_default,
        )


class _ConsoleStreamHandler(logging.StreamHandler):
    """Identify the stream handler owned by Console."""


def setup_logging() -> None:
    """Configure structured application logging without duplicate handlers."""

    log_level = _get_log_level()

    application_logger = logging.getLogger(_APPLICATION_LOGGER_NAME)
    application_logger.setLevel(log_level)
    application_logger.propagate = False

    handler = next(
        (
            existing
            for existing in application_logger.handlers
            if isinstance(existing, _ConsoleStreamHandler)
        ),
        None,
    )

    if handler is None:
        handler = _ConsoleStreamHandler()
        application_logger.addHandler(handler)

    handler.setLevel(log_level)
    handler.setFormatter(JSONFormatter())
