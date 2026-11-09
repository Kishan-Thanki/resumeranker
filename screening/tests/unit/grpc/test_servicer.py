from __future__ import annotations

import asyncio
import re
from typing import cast
from unittest.mock import AsyncMock, Mock

import pytest

import screening.grpc.servicer as servicer_module
from resumeranker.analysis.v1 import analysis_pb2
from screening.analysis.models import AnalysisReport
from screening.observability.request_context import request_id_var
from screening.sanitization.pdf import PDFExtractionError
from screening.sanitization.validation import DocumentValidationError
from screening.workflow import ScreeningWorkflow, ScreeningWorkflowError


def _make_document(
    *,
    document_id: str = "document-001",
    role: str = "resume",
    filename: str = "document.pdf",
    media_type: str = "application/pdf",
    content: bytes = b"%PDF-1.7 test content",
) -> analysis_pb2.InputDocument:
    return analysis_pb2.InputDocument(
        id=document_id,
        role=role,
        filename=filename,
        media_type=media_type,
        content=content,
    )


def _make_valid_request(
    *,
    request_id: str = "request-001",
    resume_first: bool = True,
) -> analysis_pb2.AnalyzeRequest:
    resume = _make_document(
        document_id="resume-001",
        role="resume",
        filename="resume.pdf",
        content=b"resume-pdf",
    )
    job_description = _make_document(
        document_id="job-001",
        role="job_description",
        filename="job-description.pdf",
        content=b"job-description-pdf",
    )

    documents = [resume, job_description] if resume_first else [job_description, resume]

    request = analysis_pb2.AnalyzeRequest(request_id=request_id)
    request.documents.extend(documents)
    return request


def _make_report() -> AnalysisReport:
    return AnalysisReport(
        complete_analysis="The candidate demonstrates relevant experience.",
        overall_score=85,
    )


def _make_workflow() -> tuple[ScreeningWorkflow, AsyncMock]:
    workflow_mock = Mock(spec=ScreeningWorkflow)
    analyze = AsyncMock()
    workflow_mock.analyze = analyze

    return cast(ScreeningWorkflow, workflow_mock), analyze


def test_extract_document_inputs_preserves_resume_and_job_description() -> None:
    request = _make_valid_request(resume_first=False)

    result = servicer_module._extract_document_inputs(request)

    assert result.resume_pdf == b"resume-pdf"
    assert result.resume_document_id == "resume-001"
    assert result.job_description_pdf == b"job-description-pdf"
    assert result.job_description_document_id == "job-001"


def test_extract_document_inputs_normalizes_document_metadata() -> None:
    request = analysis_pb2.AnalyzeRequest()
    request.documents.extend(
        [
            _make_document(
                document_id=" resume-001 ",
                role=" RESUME ",
                media_type=" APPLICATION/PDF; charset=binary ",
            ),
            _make_document(
                document_id=" job-001 ",
                role=" JOB_DESCRIPTION ",
            ),
        ],
    )

    result = servicer_module._extract_document_inputs(request)

    assert result.resume_document_id == "resume-001"
    assert result.job_description_document_id == "job-001"


def test_extract_document_inputs_accepts_pdf_media_type_parameters() -> None:
    request = _make_valid_request()
    request.documents[0].media_type = "application/pdf; charset=binary"

    result = servicer_module._extract_document_inputs(request)

    assert result.resume_document_id == "resume-001"


@pytest.mark.parametrize(
    "documents",
    [
        [],
        [_make_document()],
        [
            _make_document(document_id="resume-001", role="resume"),
            _make_document(document_id="job-001", role="job_description"),
            _make_document(document_id="extra-001", role="resume"),
        ],
    ],
    ids=[
        "no-documents",
        "one-document",
        "more-than-two-documents",
    ],
)
def test_extract_document_inputs_requires_exactly_two_documents(
    documents: list[analysis_pb2.InputDocument],
) -> None:
    request = analysis_pb2.AnalyzeRequest()
    request.documents.extend(documents)

    with pytest.raises(
        servicer_module.RequestValidationError,
        match="Exactly two documents are required",
    ):
        servicer_module._extract_document_inputs(request)


@pytest.mark.parametrize(
    "documents",
    [
        [
            _make_document(document_id=""),
            _make_document(
                document_id="job-001",
                role="job_description",
            ),
        ],
        [
            _make_document(document_id="duplicate"),
            _make_document(
                document_id=" duplicate ",
                role="job_description",
            ),
        ],
    ],
    ids=[
        "empty-document-id",
        "duplicate-normalized-document-ids",
    ],
)
def test_extract_document_inputs_rejects_invalid_document_ids(
    documents: list[analysis_pb2.InputDocument],
) -> None:
    request = analysis_pb2.AnalyzeRequest()
    request.documents.extend(documents)

    with pytest.raises(servicer_module.RequestValidationError):
        servicer_module._extract_document_inputs(request)


@pytest.mark.parametrize(
    "role",
    [
        "",
        "cover_letter",
        "unknown",
    ],
)
def test_extract_document_inputs_rejects_unsupported_roles(
    role: str,
) -> None:
    request = analysis_pb2.AnalyzeRequest()
    request.documents.extend(
        [
            _make_document(document_id="document-001", role=role),
            _make_document(
                document_id="job-001",
                role="job_description",
            ),
        ],
    )

    with pytest.raises(
        servicer_module.RequestValidationError,
        match="Document role must be either",
    ):
        servicer_module._extract_document_inputs(request)


def test_extract_document_inputs_rejects_duplicate_roles() -> None:
    request = analysis_pb2.AnalyzeRequest()
    request.documents.extend(
        [
            _make_document(document_id="resume-001", role="resume"),
            _make_document(document_id="resume-002", role="resume"),
        ],
    )

    with pytest.raises(
        servicer_module.RequestValidationError,
        match="Only one document with role",
    ):
        servicer_module._extract_document_inputs(request)


@pytest.mark.parametrize(
    "media_type",
    [
        "",
        "text/plain",
        "application/octet-stream",
        "application/pdfx",
    ],
)
def test_extract_document_inputs_rejects_non_pdf_media_types(
    media_type: str,
) -> None:
    request = _make_valid_request()
    request.documents[0].media_type = media_type

    with pytest.raises(
        servicer_module.RequestValidationError,
        match="must have media type 'application/pdf'",
    ):
        servicer_module._extract_document_inputs(request)


def test_resolve_request_id_generates_id_when_empty() -> None:
    request_id, error = servicer_module._resolve_request_id("")

    assert re.fullmatch(r"[0-9a-f]{32}", request_id)
    assert error is None


def test_resolve_request_id_generates_id_when_whitespace_only() -> None:
    request_id, error = servicer_module._resolve_request_id("   ")

    assert re.fullmatch(r"[0-9a-f]{32}", request_id)
    assert error is None


def test_resolve_request_id_strips_surrounding_whitespace() -> None:
    request_id, error = servicer_module._resolve_request_id("  request-001  ")

    assert request_id == "request-001"
    assert error is None


def test_resolve_request_id_accepts_maximum_length() -> None:
    value = "x" * servicer_module._MAX_REQUEST_ID_LENGTH

    request_id, error = servicer_module._resolve_request_id(value)

    assert request_id == value
    assert error is None


def test_resolve_request_id_rejects_excessive_length() -> None:
    value = "x" * (servicer_module._MAX_REQUEST_ID_LENGTH + 1)

    request_id, error = servicer_module._resolve_request_id(value)

    assert re.fullmatch(r"[0-9a-f]{32}", request_id)
    assert error == "Request ID cannot exceed 128 characters."


@pytest.mark.parametrize(
    "value",
    [
        "request\ninvalid",
        "request\x7finvalid",
        "request\u0085invalid",
        "request\u009finvalid",
    ],
    ids=[
        "newline",
        "ascii-delete",
        "unicode-next-line-control",
        "unicode-c1-control",
    ],
)
def test_resolve_request_id_rejects_control_characters(
    value: str,
) -> None:
    request_id, error = servicer_module._resolve_request_id(value)

    assert re.fullmatch(r"[0-9a-f]{32}", request_id)
    assert error == "Request ID contains invalid control characters."


@pytest.mark.asyncio
async def test_analyze_calls_workflow_and_maps_successful_report(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    workflow, analyze = _make_workflow()
    report = _make_report()
    analyze.return_value = report

    expected_response = analysis_pb2.AnalyzeResponse(
        request_id="request-001",
    )
    mapper = Mock(return_value=expected_response)

    monkeypatch.setattr(
        servicer_module,
        "map_report_to_pb",
        mapper,
    )

    servicer = servicer_module.AnalysisEngineServicer(workflow)
    request = _make_valid_request()

    response = await servicer.Analyze(request, Mock())

    assert response is expected_response

    analyze.assert_awaited_once_with(
        resume_pdf=b"resume-pdf",
        job_description_pdf=b"job-description-pdf",
    )

    mapper.assert_called_once_with(
        report,
        request_id="request-001",
        resume_document_id="resume-001",
        job_description_document_id="job-001",
    )


@pytest.mark.asyncio
async def test_analyze_accepts_documents_in_either_order(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    workflow, analyze = _make_workflow()
    analyze.return_value = _make_report()

    expected_response = analysis_pb2.AnalyzeResponse(
        request_id="request-001",
    )
    mapper = Mock(return_value=expected_response)

    monkeypatch.setattr(
        servicer_module,
        "map_report_to_pb",
        mapper,
    )

    servicer = servicer_module.AnalysisEngineServicer(workflow)
    request = _make_valid_request(resume_first=False)

    response = await servicer.Analyze(request, Mock())

    assert response is expected_response

    analyze.assert_awaited_once_with(
        resume_pdf=b"resume-pdf",
        job_description_pdf=b"job-description-pdf",
    )


@pytest.mark.asyncio
async def test_analyze_sets_request_context_during_workflow_execution() -> None:
    workflow, analyze = _make_workflow()
    report = _make_report()

    async def analyze_with_context(
        *,
        resume_pdf: bytes,
        job_description_pdf: bytes,
    ) -> AnalysisReport:
        assert request_id_var.get() == "request-001"
        assert resume_pdf == b"resume-pdf"
        assert job_description_pdf == b"job-description-pdf"
        return report

    analyze.side_effect = analyze_with_context

    servicer = servicer_module.AnalysisEngineServicer(workflow)

    await servicer.Analyze(
        _make_valid_request(),
        Mock(),
    )

    analyze.assert_awaited_once()


@pytest.mark.asyncio
async def test_analyze_returns_invalid_request_for_missing_documents() -> None:
    workflow, analyze = _make_workflow()
    servicer = servicer_module.AnalysisEngineServicer(workflow)

    request = analysis_pb2.AnalyzeRequest(
        request_id="request-001",
    )

    response = await servicer.Analyze(request, Mock())

    assert response.WhichOneof("outcome") == "error"
    assert response.request_id == "request-001"
    assert response.error.code == "INVALID_REQUEST"
    assert response.error.retryable is False

    analyze.assert_not_awaited()


@pytest.mark.asyncio
async def test_analyze_generates_request_id_when_missing() -> None:
    workflow, analyze = _make_workflow()
    servicer = servicer_module.AnalysisEngineServicer(workflow)

    request = analysis_pb2.AnalyzeRequest()

    response = await servicer.Analyze(request, Mock())

    assert response.WhichOneof("outcome") == "error"
    assert response.error.code == "INVALID_REQUEST"
    assert re.fullmatch(r"[0-9a-f]{32}", response.request_id)

    analyze.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "request_id",
    [
        "x" * 129,
        "request\ninvalid",
        "request\x7finvalid",
        "request\u0085invalid",
        "request\u009finvalid",
    ],
    ids=[
        "request-id-too-long",
        "request-id-newline",
        "request-id-delete-control",
        "request-id-unicode-next-line-control",
        "request-id-unicode-c1-control",
    ],
)
async def test_analyze_rejects_invalid_request_ids(
    request_id: str,
) -> None:
    workflow, analyze = _make_workflow()
    servicer = servicer_module.AnalysisEngineServicer(workflow)

    request = _make_valid_request(request_id=request_id)

    response = await servicer.Analyze(request, Mock())

    assert response.WhichOneof("outcome") == "error"
    assert response.error.code == "INVALID_REQUEST"
    assert re.fullmatch(r"[0-9a-f]{32}", response.request_id)

    analyze.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("error_type", "expected_code"),
    [
        (DocumentValidationError, "INVALID_DOCUMENT"),
        (PDFExtractionError, "PDF_EXTRACTION_FAILED"),
    ],
    ids=[
        "document-validation-error",
        "pdf-extraction-error",
    ],
)
async def test_analyze_maps_document_errors(
    error_type: type[Exception],
    expected_code: str,
) -> None:
    workflow, analyze = _make_workflow()
    analyze.side_effect = error_type("Document processing failed.")

    servicer = servicer_module.AnalysisEngineServicer(workflow)

    response = await servicer.Analyze(
        _make_valid_request(),
        Mock(),
    )

    assert response.WhichOneof("outcome") == "error"
    assert response.request_id == "request-001"
    assert response.error.code == expected_code
    assert response.error.message == "Document processing failed."
    assert response.error.retryable is False


@pytest.mark.asyncio
async def test_analyze_maps_workflow_errors() -> None:
    workflow, analyze = _make_workflow()
    analyze.side_effect = ScreeningWorkflowError(
        "No verifiable job description requirements were found.",
    )

    servicer = servicer_module.AnalysisEngineServicer(workflow)

    response = await servicer.Analyze(
        _make_valid_request(),
        Mock(),
    )

    assert response.WhichOneof("outcome") == "error"
    assert response.error.code == "SCREENING_FAILED"
    assert (
        response.error.message
        == "No verifiable job description requirements were found."
    )
    assert response.error.retryable is False


@pytest.mark.asyncio
async def test_analyze_does_not_expose_unexpected_exception_details() -> None:
    workflow, analyze = _make_workflow()
    analyze.side_effect = RuntimeError("provider secret must not be exposed")

    servicer = servicer_module.AnalysisEngineServicer(workflow)

    response = await servicer.Analyze(
        _make_valid_request(),
        Mock(),
    )

    assert response.WhichOneof("outcome") == "error"
    assert response.error.code == "INTERNAL_ERROR"
    assert "provider secret" not in response.error.message
    assert response.error.message == (
        "An unexpected error occurred while processing the screening request."
    )
    assert response.error.retryable is False


@pytest.mark.asyncio
async def test_analyze_propagates_cancellation() -> None:
    workflow, analyze = _make_workflow()
    analyze.side_effect = asyncio.CancelledError

    servicer = servicer_module.AnalysisEngineServicer(workflow)

    with pytest.raises(asyncio.CancelledError):
        await servicer.Analyze(
            _make_valid_request(),
            Mock(),
        )


@pytest.mark.asyncio
async def test_analyze_resets_request_context_after_success(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    workflow, analyze = _make_workflow()
    analyze.return_value = _make_report()

    mapper = Mock(
        return_value=analysis_pb2.AnalyzeResponse(
            request_id="request-001",
        ),
    )

    monkeypatch.setattr(
        servicer_module,
        "map_report_to_pb",
        mapper,
    )

    previous_request_id = request_id_var.get()
    servicer = servicer_module.AnalysisEngineServicer(workflow)

    await servicer.Analyze(
        _make_valid_request(),
        Mock(),
    )

    assert request_id_var.get() == previous_request_id


@pytest.mark.asyncio
async def test_analyze_resets_request_context_after_failure() -> None:
    workflow, analyze = _make_workflow()
    analyze.side_effect = RuntimeError("internal failure")

    previous_request_id = request_id_var.get()
    servicer = servicer_module.AnalysisEngineServicer(workflow)

    await servicer.Analyze(
        _make_valid_request(),
        Mock(),
    )

    assert request_id_var.get() == previous_request_id


@pytest.mark.asyncio
async def test_analyze_resets_request_context_after_cancellation() -> None:
    workflow, analyze = _make_workflow()
    analyze.side_effect = asyncio.CancelledError

    previous_request_id = request_id_var.get()
    servicer = servicer_module.AnalysisEngineServicer(workflow)

    with pytest.raises(asyncio.CancelledError):
        await servicer.Analyze(
            _make_valid_request(),
            Mock(),
        )

    assert request_id_var.get() == previous_request_id
