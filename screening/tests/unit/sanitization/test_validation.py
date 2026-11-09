from __future__ import annotations

import pytest

from screening.sanitization.validation import (
    MAX_DOCUMENT_SIZE_BYTES,
    PDF_HEADER_SEARCH_BYTES,
    PDF_SIGNATURE,
    DocumentValidationError,
    validate_documents,
)


def _valid_pdf() -> bytes:
    return b"%PDF-1.7\nTest PDF content"


def _pdf_with_signature_at(offset: int) -> bytes:
    return (
        b"x" * offset
        + PDF_SIGNATURE
        + b"x" * max(0, PDF_HEADER_SEARCH_BYTES - offset - len(PDF_SIGNATURE))
    )


def test_validate_documents_accepts_two_valid_pdfs() -> None:
    validate_documents(
        resume_pdf=_valid_pdf(),
        job_description_pdf=_valid_pdf(),
    )


def test_validate_documents_accepts_pdf_signature_within_header() -> None:
    pdf = b" " * 100 + _valid_pdf()

    validate_documents(
        resume_pdf=pdf,
        job_description_pdf=_valid_pdf(),
    )


def test_validate_documents_accepts_signature_at_last_valid_header_position() -> None:
    pdf = _pdf_with_signature_at(
        PDF_HEADER_SEARCH_BYTES - len(PDF_SIGNATURE),
    )

    assert PDF_SIGNATURE in pdf[:PDF_HEADER_SEARCH_BYTES]

    validate_documents(
        resume_pdf=pdf,
        job_description_pdf=_valid_pdf(),
    )


def test_validate_documents_rejects_signature_at_first_invalid_header_position() -> (
    None
):
    pdf = _pdf_with_signature_at(
        PDF_HEADER_SEARCH_BYTES - len(PDF_SIGNATURE) + 1,
    )

    assert PDF_SIGNATURE not in pdf[:PDF_HEADER_SEARCH_BYTES]
    assert PDF_SIGNATURE in pdf

    with pytest.raises(
        DocumentValidationError,
        match="Resume does not appear to be a PDF",
    ):
        validate_documents(
            resume_pdf=pdf,
            job_description_pdf=_valid_pdf(),
        )


@pytest.mark.parametrize(
    "invalid_pdf",
    [
        None,
        "not-a-pdf",
        bytearray(b"%PDF-1.7"),
        memoryview(b"%PDF-1.7"),
        123,
    ],
)
def test_validate_documents_rejects_non_bytes_resume(
    invalid_pdf: object,
) -> None:
    with pytest.raises(
        DocumentValidationError,
        match="Resume must be provided as PDF bytes",
    ):
        validate_documents(
            resume_pdf=invalid_pdf,  # type: ignore[arg-type]
            job_description_pdf=_valid_pdf(),
        )


@pytest.mark.parametrize(
    "invalid_pdf",
    [
        None,
        "not-a-pdf",
        bytearray(b"%PDF-1.7"),
        memoryview(b"%PDF-1.7"),
        123,
    ],
)
def test_validate_documents_rejects_non_bytes_job_description(
    invalid_pdf: object,
) -> None:
    with pytest.raises(
        DocumentValidationError,
        match="Job description must be provided as PDF bytes",
    ):
        validate_documents(
            resume_pdf=_valid_pdf(),
            job_description_pdf=invalid_pdf,  # type: ignore[arg-type]
        )


@pytest.mark.parametrize(
    ("resume_pdf", "job_description_pdf", "expected_message"),
    [
        (
            b"",
            _valid_pdf(),
            "Resume PDF cannot be empty",
        ),
        (
            _valid_pdf(),
            b"",
            "Job description PDF cannot be empty",
        ),
    ],
)
def test_validate_documents_rejects_empty_pdfs(
    resume_pdf: bytes,
    job_description_pdf: bytes,
    expected_message: str,
) -> None:
    with pytest.raises(
        DocumentValidationError,
        match=expected_message,
    ):
        validate_documents(
            resume_pdf=resume_pdf,
            job_description_pdf=job_description_pdf,
        )


@pytest.mark.parametrize(
    ("resume_pdf", "job_description_pdf", "expected_message"),
    [
        (
            b"x" * (MAX_DOCUMENT_SIZE_BYTES + 1),
            _valid_pdf(),
            "Resume PDF exceeds the 10 MiB size limit",
        ),
        (
            _valid_pdf(),
            b"x" * (MAX_DOCUMENT_SIZE_BYTES + 1),
            "Job description PDF exceeds the 10 MiB size limit",
        ),
    ],
)
def test_validate_documents_rejects_oversized_pdfs(
    resume_pdf: bytes,
    job_description_pdf: bytes,
    expected_message: str,
) -> None:
    with pytest.raises(
        DocumentValidationError,
        match=expected_message,
    ):
        validate_documents(
            resume_pdf=resume_pdf,
            job_description_pdf=job_description_pdf,
        )


@pytest.mark.parametrize(
    "invalid_pdf",
    [
        b"plain text pretending to be a PDF",
        b"<html><body>Not a PDF</body></html>",
        b"%PXD-1.7",
        b"x" * PDF_HEADER_SEARCH_BYTES + b"%PDF-1.7",
    ],
)
def test_validate_documents_rejects_invalid_resume_signatures(
    invalid_pdf: bytes,
) -> None:
    with pytest.raises(
        DocumentValidationError,
        match="Resume does not appear to be a PDF",
    ):
        validate_documents(
            resume_pdf=invalid_pdf,
            job_description_pdf=_valid_pdf(),
        )


def test_validate_documents_rejects_invalid_job_description_signature() -> None:
    with pytest.raises(
        DocumentValidationError,
        match="Job description does not appear to be a PDF",
    ):
        validate_documents(
            resume_pdf=_valid_pdf(),
            job_description_pdf=b"not-a-pdf",
        )


def test_validate_documents_accepts_resume_at_size_limit() -> None:
    pdf = PDF_SIGNATURE + b"x" * (MAX_DOCUMENT_SIZE_BYTES - len(PDF_SIGNATURE))

    assert len(pdf) == MAX_DOCUMENT_SIZE_BYTES

    validate_documents(
        resume_pdf=pdf,
        job_description_pdf=_valid_pdf(),
    )


def test_validate_documents_accepts_job_description_at_size_limit() -> None:
    pdf = PDF_SIGNATURE + b"x" * (MAX_DOCUMENT_SIZE_BYTES - len(PDF_SIGNATURE))

    assert len(pdf) == MAX_DOCUMENT_SIZE_BYTES

    validate_documents(
        resume_pdf=_valid_pdf(),
        job_description_pdf=pdf,
    )
