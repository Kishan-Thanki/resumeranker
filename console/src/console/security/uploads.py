"""Framework-independent PDF upload validation."""

from __future__ import annotations

MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024


def validate_pdf_bytes(content: bytes, label: str) -> None:
    """Validate an uploaded PDF before forwarding it to Screening."""

    if not isinstance(content, bytes):
        raise TypeError(f"{label} must contain PDF bytes.")

    if not content:
        raise ValueError(f"{label} PDF is empty.")

    if len(content) > MAX_FILE_SIZE_BYTES:
        raise ValueError(f"{label} exceeds the 10 MiB upload limit.")

    if b"%PDF-" not in content[:1024]:
        raise ValueError(f"{label} is not a valid PDF document.")
