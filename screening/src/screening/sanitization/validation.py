from __future__ import annotations

PDF_SIGNATURE = b"%PDF-"
PDF_HEADER_SEARCH_BYTES = 1024

MAX_DOCUMENT_SIZE_MIB = 10
MAX_DOCUMENT_SIZE_BYTES = MAX_DOCUMENT_SIZE_MIB * 1024 * 1024


class DocumentValidationError(ValueError):
    """Raised when a document contains invalid input."""


def validate_documents(
    *,
    resume_pdf: bytes,
    job_description_pdf: bytes,
) -> None:
    _validate_pdf(resume_pdf, "Resume")
    _validate_pdf(job_description_pdf, "Job description")


def _validate_pdf(pdf_data: bytes, document_name: str) -> None:
    if not isinstance(pdf_data, bytes):
        raise DocumentValidationError(f"{document_name} must be provided as PDF bytes.")

    if not pdf_data:
        raise DocumentValidationError(f"{document_name} PDF cannot be empty.")

    if len(pdf_data) > MAX_DOCUMENT_SIZE_BYTES:
        raise DocumentValidationError(
            f"{document_name} PDF exceeds the {MAX_DOCUMENT_SIZE_MIB} MiB size limit."
        )

    header = pdf_data[:PDF_HEADER_SEARCH_BYTES]

    if PDF_SIGNATURE not in header:
        raise DocumentValidationError(f"{document_name} does not appear to be a PDF.")
