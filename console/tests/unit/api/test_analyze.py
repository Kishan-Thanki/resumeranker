from __future__ import annotations

from dataclasses import dataclass

from fastapi.testclient import TestClient

from console.analysis.models import AnalysisResult
from console.api import routes
from console.api.app import create_app
from console.application.models import AnalysisMetadata, AnalysisOutcome
from console.security.request_limits import MAX_REQUEST_BODY_BYTES
from console.security.uploads import MAX_FILE_SIZE_BYTES

TERMS = {
    "terms_version": "2026-09-02-v3",
}

HEADERS = {
    "X-ResumeRanker-Consent": "accepted",
}

PDF = b"%PDF-1.7\nsample"


def documents(resume: bytes = PDF):
    return {
        "resume": ("resume.pdf", resume, "application/pdf"),
        "job_description": ("jd.pdf", PDF, "application/pdf"),
    }


def test_consent_required() -> None:
    with TestClient(create_app()) as client:
        response = client.post(
            "/api/analyze",
            data=TERMS,
            files=documents(),
        )

    assert response.status_code == 403


def test_outdated_terms_rejected() -> None:
    with TestClient(create_app()) as client:
        response = client.post(
            "/api/analyze",
            data={"terms_version": "outdated"},
            files=documents(),
            headers=HEADERS,
        )

    assert response.status_code == 403


def test_invalid_pdf_rejected() -> None:
    with TestClient(create_app()) as client:
        response = client.post(
            "/api/analyze",
            data=TERMS,
            files=documents(b"not a PDF"),
            headers=HEADERS,
        )

    assert response.status_code == 400


def test_pdf_over_limit_rejected() -> None:
    oversized = b"%PDF-" + b"x" * MAX_FILE_SIZE_BYTES

    with TestClient(create_app()) as client:
        response = client.post(
            "/api/analyze",
            data=TERMS,
            files=documents(oversized),
            headers=HEADERS,
        )

    assert response.status_code == 400


def test_total_body_limit() -> None:
    with TestClient(create_app()) as client:
        response = client.post(
            "/api/analyze",
            content=b"x" * (MAX_REQUEST_BODY_BYTES + 1),
            headers={"Content-Type": "application/octet-stream"},
        )

    assert response.status_code == 413


def test_rate_limited() -> None:
    app = create_app()
    app.state.rate_limiter.check = lambda key: (False, 30.0, False)

    with TestClient(app) as client:
        response = client.post(
            "/api/analyze",
            data=TERMS,
            files=documents(),
            headers=HEADERS,
        )

    assert response.status_code == 429
    assert response.headers["retry-after"] == "31"


def test_successful_analysis(monkeypatch) -> None:
    result = AnalysisResult(
        summary="Evidence-based assessment.",
        overall_score=72,
        matched_skills=("Python",),
        missing_critical_skills=(),
        sections=(),
    )

    outcome = AnalysisOutcome(
        result=result,
        error=None,
        metadata=AnalysisMetadata(
            request_id="test-001",
            elapsed_seconds=1.0,
        ),
    )

    @dataclass
    class FakeWorkflow:
        connection: object

        def analyze(self, **kwargs):
            assert kwargs["resume_pdf"] == PDF
            assert kwargs["jd_pdf"] == PDF
            return outcome

    monkeypatch.setattr(routes, "AnalysisWorkflow", FakeWorkflow)

    with TestClient(create_app()) as client:
        response = client.post(
            "/api/analyze",
            data=TERMS,
            files=documents(),
            headers=HEADERS,
        )

    assert response.status_code == 200
    assert response.json()["result"]["overall_score"] == 72
    assert response.json()["result"]["summary"] == ("Evidence-based assessment.")
    assert response.headers["cache-control"] == "no-store"


def test_screening_failure_returns_safe_message(monkeypatch) -> None:
    from console.analysis.models import AnalysisServiceError

    outcome = AnalysisOutcome(
        result=None,
        error=AnalysisServiceError(
            code="SCREENING_FAILED",
            message="Internal provider details",
            retryable=False,
        ),
        metadata=AnalysisMetadata(
            request_id="test-error",
            elapsed_seconds=1.0,
        ),
    )

    class FakeWorkflow:
        def __init__(self, connection: object) -> None:
            pass

        def analyze(self, **kwargs: object) -> AnalysisOutcome:
            return outcome

    monkeypatch.setattr(routes, "AnalysisWorkflow", FakeWorkflow)

    with TestClient(create_app()) as client:
        response = client.post(
            "/api/analyze",
            data=TERMS,
            files=documents(),
            headers=HEADERS,
        )

    assert response.status_code == 502
    assert "Internal provider details" not in response.text
    assert "error" in response.json()


def test_missing_documents_rejected() -> None:
    with TestClient(create_app()) as client:
        response = client.post(
            "/api/analyze",
            data=TERMS,
            headers=HEADERS,
        )

    assert response.status_code == 422


def test_concurrent_analysis_rejected() -> None:
    app = create_app()
    assert app.state.analysis_slots.acquire(blocking=False)

    try:
        with TestClient(app) as client:
            response = client.post(
                "/api/analyze",
                data=TERMS,
                files=documents(),
                headers=HEADERS,
            )

        assert response.status_code == 503
        assert "Another analysis is running" in response.json()["error"]["message"]
    finally:
        app.state.analysis_slots.release()


def test_unexpected_workflow_failure_returns_safe_error(monkeypatch) -> None:
    class FailingWorkflow:
        def __init__(self, connection: object) -> None:
            pass

        def analyze(self, **kwargs: object) -> AnalysisOutcome:
            raise RuntimeError("Sensitive internal provider details")

    monkeypatch.setattr(routes, "AnalysisWorkflow", FailingWorkflow)

    app = create_app()

    with TestClient(app) as client:
        response = client.post(
            "/api/analyze",
            data=TERMS,
            files=documents(),
            headers=HEADERS,
        )

    assert response.status_code == 500
    assert "Sensitive internal provider details" not in response.text

    # The analysis slot must be released after an exception.
    assert app.state.analysis_slots.acquire(blocking=False)
    app.state.analysis_slots.release()
