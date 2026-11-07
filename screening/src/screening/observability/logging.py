from __future__ import annotations

import json
import logging
import os
import traceback
from datetime import UTC, datetime

from screening.observability.request_context import request_id_var

_SERVICE_NAME = "screening"

_LOG_LEVELS: dict[str, int] = {
    "DEBUG": logging.DEBUG,
    "INFO": logging.INFO,
    "WARNING": logging.WARNING,
    "ERROR": logging.ERROR,
    "CRITICAL": logging.CRITICAL,
}

_RESERVED_LOG_RECORD_FIELDS = frozenset(
    logging.makeLogRecord({}).__dict__
)


def _json_default(value: object) -> str:
    return f"<{type(value).__name__}>"


def _get_log_level() -> int:
    level_name = os.getenv("LOG_LEVEL", "INFO").strip().upper() or "INFO"

    if level_name not in _LOG_LEVELS:
        allowed_levels = ", ".join(_LOG_LEVELS)
        raise ValueError(
            f"Invalid LOG_LEVEL '{level_name}'. "
            f"Expected one of: {allowed_levels}."
        )

    return _LOG_LEVELS[level_name]


class JSONFormatter(logging.Formatter):
    """Format log records as structured JSON."""

    def format(self, record: logging.LogRecord) -> str:
        log_obj: dict[str, object] = {
            "timestamp": datetime.fromtimestamp(
                record.created,
                tz=UTC,
            ).isoformat().replace("+00:00", "Z"),
            "level": record.levelname,
            "message": record.getMessage(),
            "logger": record.name,
            "service": _SERVICE_NAME,
        }

        request_id = request_id_var.get()

        if request_id:
            log_obj["request_id"] = request_id

        attributes = {
            key: value
            for key, value in record.__dict__.items()
            if key not in _RESERVED_LOG_RECORD_FIELDS
        }

        if attributes:
            log_obj["attributes"] = attributes

        if record.exc_info:
            log_obj["exception"] = "".join(
                traceback.format_exception(*record.exc_info)
            )

        if record.stack_info:
            log_obj["stack_info"] = record.stack_info

        return json.dumps(
            log_obj,
            ensure_ascii=False,
            default=_json_default,
        )


class _ScreeningStreamHandler(logging.StreamHandler):
    """Identify the stream handler owned by Screening."""


def setup_logging() -> None:
    """Configure structured application logging."""

    log_level = _get_log_level()

    application_logger = logging.getLogger(_SERVICE_NAME)

    application_logger.setLevel(log_level)
    application_logger.propagate = False

    handler = next(
        (
            existing
            for existing in application_logger.handlers
            if isinstance(existing, _ScreeningStreamHandler)
        ),
        None,
    )

    if handler is None:
        handler = _ScreeningStreamHandler()
        application_logger.addHandler(handler)

    handler.setLevel(log_level)
    handler.setFormatter(JSONFormatter())
