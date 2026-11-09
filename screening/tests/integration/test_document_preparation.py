# =============================================================================
# AI-ASSISTED TEST FILE
# Generated with AI coding assistance.
# Do not modify directly. Update the corresponding test-generation instructions
# and regenerate this file when changes are required.
# =============================================================================

from __future__ import annotations

from unittest.mock import Mock, call

import pytest

import screening.workflow as workflow_module
from screening.sanitization.validation import DocumentValidationError
from screening.workflow import (
    RedactedDocuments,
    prepare_documents_for_analysis,
)

_VALID_RESUME_PDF = b"%PDF-1.7\nResume content"
_VALID_JOB_DESCRIPTION_PDF = b"%PDF-1.7\nJob description content"


def test_prepare_documents_for_analysis_sanitizes_both_documents(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sanitize_document = Mock(
        side_effect=[
            "<PERSON> resume content",
            "<PERSON> job description content",
        ],
    )

    monkeypatch.setattr(
        workflow_module,
        "sanitize_document",
        sanitize_document,
    )

    result = prepare_documents_for_analysis(
        resume_pdf=_VALID_RESUME_PDF,
        job_description_pdf=_VALID_JOB_DESCRIPTION_PDF,
    )

    assert result == RedactedDocuments(
        resume_text="<PERSON> resume content",
        job_description_text="<PERSON> job description content",
    )

    assert sanitize_document.call_args_list == [
        call(_VALID_RESUME_PDF, "Resume"),
        call(_VALID_JOB_DESCRIPTION_PDF, "Job description"),
    ]


@pytest.mark.parametrize(
    ("resume_pdf", "job_description_pdf", "expected_message"),
    [
        (
            b"not a PDF",
            _VALID_JOB_DESCRIPTION_PDF,
            "Resume does not appear to be a PDF",
        ),
        (
            _VALID_RESUME_PDF,
            b"not a PDF",
            "Job description does not appear to be a PDF",
        ),
    ],
)
def test_prepare_documents_for_analysis_rejects_invalid_pdf_before_sanitization(
    monkeypatch: pytest.MonkeyPatch,
    resume_pdf: bytes,
    job_description_pdf: bytes,
    expected_message: str,
) -> None:
    sanitize_document = Mock()

    monkeypatch.setattr(
        workflow_module,
        "sanitize_document",
        sanitize_document,
    )

    with pytest.raises(
        DocumentValidationError,
        match=expected_message,
    ):
        prepare_documents_for_analysis(
            resume_pdf=resume_pdf,
            job_description_pdf=job_description_pdf,
        )

    sanitize_document.assert_not_called()
