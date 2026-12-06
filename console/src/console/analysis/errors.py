from __future__ import annotations

from console.analysis.models import AnalysisServiceError

ERROR_MESSAGES: dict[str, str] = {
    "INVALID_REQUEST": (
        "The analysis request was invalid. Please check the uploaded documents."
    ),
    "INVALID_DOCUMENT": (
        "One of the uploaded PDFs is invalid. Please upload valid PDF documents."
    ),
    "PDF_EXTRACTION_FAILED": (
        "We couldn't extract readable text from one of the PDFs. "
        "Please check that the PDF contains selectable text."
    ),
    "SCREENING_FAILED": (
        "We couldn't complete the analysis. Please review the documents and try again."
    ),
    "INTERNAL_ERROR": ("An unexpected error occurred. Please try again later."),
    "GRPC_ERROR": (
        "We couldn't connect to the analysis service. Please try again shortly."
    ),
}

UNKNOWN_ERROR_MESSAGE = "We couldn't complete the analysis right now. Please try again."


def format_analysis_error(
    error: AnalysisServiceError | str,
) -> tuple[str, str]:
    """Convert Screening or transport errors into user-facing messages."""

    if isinstance(error, AnalysisServiceError):
        code = error.code.strip() or "UNKNOWN_ERROR"
    elif isinstance(error, str):
        code = (
            "GRPC_ERROR"
            if error.startswith("Could not communicate with the analysis service:")
            else "UNKNOWN_ERROR"
        )
    else:
        raise TypeError("Error must be an AnalysisServiceError or string.")

    return code, ERROR_MESSAGES.get(code, UNKNOWN_ERROR_MESSAGE)
