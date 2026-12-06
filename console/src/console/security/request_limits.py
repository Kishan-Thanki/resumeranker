"""HTTP request-size and multipart memory limits."""

from __future__ import annotations

from starlette.formparsers import MultiPartParser

from console.security.uploads import MAX_FILE_SIZE_BYTES

MAX_REQUEST_BODY_BYTES = 2 * MAX_FILE_SIZE_BYTES + 64 * 1024


def configure_multipart_memory() -> None:
    """Keep accepted multipart uploads in memory."""

    MultiPartParser.spool_max_size = MAX_REQUEST_BODY_BYTES + 1
