from __future__ import annotations

import pytest

from console.analysis.errors import (
    UNKNOWN_ERROR_MESSAGE,
    format_analysis_error,
)
from console.analysis.models import AnalysisServiceError


@pytest.mark.parametrize(
    ("code", "expected_message"),
    [
        (
            "INVALID_REQUEST",
            "The analysis request was invalid. Please check the uploaded documents.",
        ),
        (
            "INVALID_DOCUMENT",
            "One of the uploaded PDFs is invalid. Please upload valid PDF documents.",
        ),
        (
            "PDF_EXTRACTION_FAILED",
            (
                "We couldn't extract readable text from one of the PDFs. "
                "Please check that the PDF contains selectable text."
            ),
        ),
        (
            "SCREENING_FAILED",
            "We couldn't complete the analysis. Please review the documents and try again.",
        ),
        (
            "INTERNAL_ERROR",
            "An unexpected error occurred. Please try again later.",
        ),
    ],
)
def test_format_known_service_errors(
    code: str,
    expected_message: str,
) -> None:
    error = AnalysisServiceError(
        code=code,
        message="Internal backend details.",
        retryable=False,
    )

    result_code, message = format_analysis_error(error)

    assert result_code == code
    assert message == expected_message


def test_format_grpc_transport_error() -> None:
    error = (
        "Could not communicate with the analysis service: "
        "[UNAVAILABLE] Connection refused."
    )

    code, message = format_analysis_error(error)

    assert code == "GRPC_ERROR"
    assert message == (
        "We couldn't connect to the analysis service. Please try again shortly."
    )


def test_format_unknown_string_error() -> None:
    code, message = format_analysis_error("Unexpected failure.")

    assert code == "UNKNOWN_ERROR"
    assert message == UNKNOWN_ERROR_MESSAGE


def test_format_unknown_service_error() -> None:
    error = AnalysisServiceError(
        code="UNRECOGNIZED_CODE",
        message="Internal details.",
        retryable=True,
    )

    code, message = format_analysis_error(error)

    assert code == "UNRECOGNIZED_CODE"
    assert message == UNKNOWN_ERROR_MESSAGE


def test_format_empty_service_error_code() -> None:
    error = AnalysisServiceError(
        code="   ",
        message="Missing error code.",
        retryable=False,
    )

    code, message = format_analysis_error(error)

    assert code == "UNKNOWN_ERROR"
    assert message == UNKNOWN_ERROR_MESSAGE


def test_format_rejects_invalid_error_type() -> None:
    with pytest.raises(TypeError, match="AnalysisServiceError or string"):
        format_analysis_error(123)  # type: ignore[arg-type]
