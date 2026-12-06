from __future__ import annotations

from starlette.formparsers import MultiPartParser

from console.security.request_limits import (
    MAX_REQUEST_BODY_BYTES,
    configure_multipart_memory,
)
from console.security.uploads import MAX_FILE_SIZE_BYTES


def test_request_limit_allows_two_pdfs() -> None:
    assert MAX_REQUEST_BODY_BYTES > 2 * MAX_FILE_SIZE_BYTES


def test_multipart_spool_threshold(monkeypatch) -> None:
    monkeypatch.setattr(MultiPartParser, "spool_max_size", 1024)

    configure_multipart_memory()

    assert MultiPartParser.spool_max_size > MAX_REQUEST_BODY_BYTES
