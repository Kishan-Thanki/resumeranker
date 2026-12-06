from __future__ import annotations

import pytest

import screening.workflow as workflow_module


def test_prepare_documents_for_analysis(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[object, ...]] = []

    def fake_validate(
        *,
        resume_pdf: bytes,
        job_description_pdf: bytes,
    ) -> None:
        calls.append(("validate", resume_pdf, job_description_pdf))

    def fake_sanitize(
        pdf_bytes: bytes,
        document_name: str,
    ) -> str:
        calls.append(("sanitize", pdf_bytes, document_name))
        return f"redacted-{document_name.lower()}"

    monkeypatch.setattr(
        workflow_module,
        "validate_documents",
        fake_validate,
    )
    monkeypatch.setattr(
        workflow_module,
        "sanitize_document",
        fake_sanitize,
    )

    result = workflow_module.prepare_documents_for_analysis(
        resume_pdf=b"resume",
        job_description_pdf=b"job-description",
    )

    assert result.resume_text == "redacted-resume"
    assert result.job_description_text == "redacted-job description"

    assert calls == [
        ("validate", b"resume", b"job-description"),
        ("sanitize", b"resume", "Resume"),
        ("sanitize", b"job-description", "Job description"),
    ]
