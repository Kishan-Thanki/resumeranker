from __future__ import annotations

import pytest

from console.security.uploads import (
    MAX_FILE_SIZE_BYTES,
    validate_pdf_bytes,
)


def test_valid_pdf() -> None:
    validate_pdf_bytes(b"%PDF-1.7\nexample", "Resume")


def test_pdf_header_with_leading_bytes() -> None:
    validate_pdf_bytes(b"prefix%PDF-1.7", "Resume")


def test_empty_pdf() -> None:
    with pytest.raises(ValueError, match="empty"):
        validate_pdf_bytes(b"", "Resume")


def test_invalid_pdf() -> None:
    with pytest.raises(ValueError, match="not a valid PDF"):
        validate_pdf_bytes(b"ordinary text", "Resume")


def test_oversized_pdf() -> None:
    with pytest.raises(ValueError, match="10 MiB"):
        validate_pdf_bytes(
            b"%PDF-" + b"x" * MAX_FILE_SIZE_BYTES,
            "Resume",
        )


def test_invalid_input_type() -> None:
    with pytest.raises(TypeError, match="PDF bytes"):
        validate_pdf_bytes(None, "Resume")  # type: ignore[arg-type]
