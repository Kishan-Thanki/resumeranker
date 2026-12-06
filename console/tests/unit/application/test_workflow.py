from __future__ import annotations

from console.analysis.models import AnalysisServiceError
from console.application.workflow import AnalysisWorkflow
from console.config import ConnectionConfig
from resumeranker.analysis.v1 import analysis_pb2


def _config() -> ConnectionConfig:
    return ConnectionConfig(
        host="localhost",
        port=50051,
        timeout_seconds=30.0,
    )


def test_workflow_success(monkeypatch) -> None:
    response = analysis_pb2.AnalyzeResponse(
        report=analysis_pb2.AnalysisReport(
            summary="Candidate demonstrates strong alignment.",
            overall_score=85,
        )
    )

    def fake_client(*args, **kwargs):
        return response, None, "request-123", 1.5

    monkeypatch.setattr(
        "console.application.workflow.call_analysis_service",
        fake_client,
    )

    outcome = AnalysisWorkflow(_config()).analyze(
        jd_pdf=b"jd",
        resume_pdf=b"resume",
        jd_filename="role.pdf",
        resume_filename="candidate.pdf",
    )

    assert outcome.result is not None
    assert outcome.result.summary == "Candidate demonstrates strong alignment."
    assert outcome.result.overall_score == 85
    assert outcome.error is None
    assert outcome.metadata.request_id == "request-123"
    assert outcome.metadata.elapsed_seconds == 1.5


def test_workflow_backend_error(monkeypatch) -> None:
    response = analysis_pb2.AnalyzeResponse(
        error=analysis_pb2.AnalysisError(
            code="INVALID_DOCUMENT",
            message="Invalid PDF.",
            retryable=False,
        )
    )

    monkeypatch.setattr(
        "console.application.workflow.call_analysis_service",
        lambda *args, **kwargs: (response, None, "request-456", 0.5),
    )

    outcome = AnalysisWorkflow(_config()).analyze(
        jd_pdf=b"jd",
        resume_pdf=b"resume",
    )

    assert outcome.result is None
    assert isinstance(outcome.error, AnalysisServiceError)
    assert outcome.error.code == "INVALID_DOCUMENT"
    assert outcome.error.message == "Invalid PDF."
    assert outcome.error.retryable is False
    assert outcome.metadata.request_id == "request-456"


def test_workflow_transport_error(monkeypatch) -> None:
    transport_error = (
        "Could not communicate with the analysis service: "
        "[UNAVAILABLE] Connection refused."
    )

    monkeypatch.setattr(
        "console.application.workflow.call_analysis_service",
        lambda *args, **kwargs: (None, transport_error, "request-789", 2.0),
    )

    outcome = AnalysisWorkflow(_config()).analyze(
        jd_pdf=b"jd",
        resume_pdf=b"resume",
    )

    assert outcome.result is None
    assert isinstance(outcome.error, AnalysisServiceError)
    assert outcome.error.code == "GRPC_ERROR"
    assert outcome.error.message == transport_error
    assert outcome.error.retryable is False
    assert outcome.metadata.elapsed_seconds == 2.0


def test_workflow_missing_response(monkeypatch) -> None:
    monkeypatch.setattr(
        "console.application.workflow.call_analysis_service",
        lambda *args, **kwargs: (None, None, "request-000", 0.1),
    )

    outcome = AnalysisWorkflow(_config()).analyze(
        jd_pdf=b"jd",
        resume_pdf=b"resume",
    )

    assert outcome.result is None
    assert isinstance(outcome.error, AnalysisServiceError)
    assert outcome.error.code == "INTERNAL_ERROR"
    assert outcome.metadata.request_id == "request-000"


def test_workflow_forwards_filenames(monkeypatch) -> None:
    received = {}

    def fake_client(config, jd_pdf, resume_pdf, **kwargs):
        received.update(kwargs)
        return (
            analysis_pb2.AnalyzeResponse(
                report=analysis_pb2.AnalysisReport(summary="Completed.")
            ),
            None,
            "request-abc",
            0.2,
        )

    monkeypatch.setattr(
        "console.application.workflow.call_analysis_service",
        fake_client,
    )

    AnalysisWorkflow(_config()).analyze(
        jd_pdf=b"jd",
        resume_pdf=b"resume",
        jd_filename="job.pdf",
        resume_filename="cv.pdf",
    )

    assert received == {
        "jd_filename": "job.pdf",
        "resume_filename": "cv.pdf",
    }
