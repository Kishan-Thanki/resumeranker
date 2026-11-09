from __future__ import annotations

import asyncio
import logging
import unicodedata
from dataclasses import dataclass
from uuid import uuid4

import grpc
from resumeranker.analysis.v1 import analysis_pb2, analysis_pb2_grpc
from screening.grpc.mappers import map_report_to_pb
from screening.observability.request_context import request_id_var
from screening.sanitization.pdf import PDFExtractionError
from screening.sanitization.validation import DocumentValidationError
from screening.workflow import ScreeningWorkflow, ScreeningWorkflowError

logger = logging.getLogger(__name__)

_MAX_REQUEST_ID_LENGTH = 128

_RESUME_ROLE = "resume"
_JOB_DESCRIPTION_ROLE = "job_description"

_EXPECTED_ROLES = frozenset(
    {
        _RESUME_ROLE,
        _JOB_DESCRIPTION_ROLE,
    }
)


class RequestValidationError(ValueError):
    """Raised when a gRPC analysis request has an invalid structure."""


@dataclass(frozen=True, slots=True)
class _DocumentInputs:
    """Validated document inputs extracted from a gRPC request."""

    resume_pdf: bytes
    resume_document_id: str
    job_description_pdf: bytes
    job_description_document_id: str


def _resolve_request_id(value: str) -> tuple[str, str | None]:
    """Resolve a request ID and report any validation error."""

    if not value.strip():
        return uuid4().hex, None

    request_id = value.strip()

    if len(request_id) > _MAX_REQUEST_ID_LENGTH:
        return (
            uuid4().hex,
            f"Request ID cannot exceed {_MAX_REQUEST_ID_LENGTH} characters.",
        )

    if any(unicodedata.category(character) == "Cc" for character in request_id):
        return uuid4().hex, "Request ID contains invalid control characters."

    return request_id, None


def _extract_document_inputs(
    request: analysis_pb2.AnalyzeRequest,
) -> _DocumentInputs:
    """Validate and identify the resume and job-description documents."""

    if len(request.documents) != 2:
        raise RequestValidationError(
            "Exactly two documents are required: one resume and one job description."
        )

    documents_by_role: dict[str, analysis_pb2.InputDocument] = {}
    document_ids: set[str] = set()

    for document in request.documents:
        document_id = document.id.strip()

        if not document_id:
            raise RequestValidationError("Every document must have a non-empty ID.")

        if document_id in document_ids:
            raise RequestValidationError(f"Duplicate document ID: {document_id!r}.")

        document_ids.add(document_id)

        role = document.role.strip().casefold()

        if role not in _EXPECTED_ROLES:
            raise RequestValidationError(
                "Document role must be either 'resume' or 'job_description'."
            )

        if role in documents_by_role:
            raise RequestValidationError(
                f"Only one document with role {role!r} is allowed."
            )

        media_type = document.media_type.split(";", maxsplit=1)[0]
        media_type = media_type.strip().casefold()

        if media_type != "application/pdf":
            raise RequestValidationError(
                f"Document {document_id!r} must have media type 'application/pdf'."
            )

        documents_by_role[role] = document

    resume = documents_by_role[_RESUME_ROLE]
    job_description = documents_by_role[_JOB_DESCRIPTION_ROLE]

    return _DocumentInputs(
        resume_pdf=resume.content,
        resume_document_id=resume.id.strip(),
        job_description_pdf=job_description.content,
        job_description_document_id=job_description.id.strip(),
    )


def _error_response(
    *,
    request_id: str,
    code: str,
    message: str,
    retryable: bool = False,
) -> analysis_pb2.AnalyzeResponse:
    """Construct a structured analysis error response."""

    return analysis_pb2.AnalyzeResponse(
        error=analysis_pb2.AnalysisError(
            code=code,
            message=message,
            retryable=retryable,
        ),
        request_id=request_id,
    )


class AnalysisEngineServicer(
    analysis_pb2_grpc.AnalysisEngineServiceServicer,
):
    """Handle gRPC requests for resume screening."""

    def __init__(self, workflow: ScreeningWorkflow) -> None:
        self._workflow = workflow

    async def Analyze(
        self,
        request: analysis_pb2.AnalyzeRequest,
        context: grpc.aio.ServicerContext,
    ) -> analysis_pb2.AnalyzeResponse:
        """Execute screening and return the report or a structured error."""

        request_id, request_id_error = _resolve_request_id(
            request.request_id,
        )

        context_token = request_id_var.set(request_id)

        try:
            logger.info("Received gRPC Analyze request")

            if request_id_error is not None:
                raise RequestValidationError(request_id_error)

            documents = _extract_document_inputs(request)

            logger.info("Analysis request validated")

            report = await self._workflow.analyze(
                resume_pdf=documents.resume_pdf,
                job_description_pdf=documents.job_description_pdf,
            )

            response = map_report_to_pb(
                report,
                request_id=request_id,
                resume_document_id=documents.resume_document_id,
                job_description_document_id=documents.job_description_document_id,
            )

            logger.info("gRPC Analyze request completed")

            return response

        except asyncio.CancelledError:
            logger.info("Analyze request cancelled")
            raise

        except RequestValidationError as exc:
            logger.warning(
                "Analysis request rejected",
                extra={"error_code": "INVALID_REQUEST"},
            )

            return _error_response(
                request_id=request_id,
                code="INVALID_REQUEST",
                message=str(exc),
            )

        except DocumentValidationError as exc:
            logger.warning(
                "Analysis document validation failed",
                extra={"error_code": "INVALID_DOCUMENT"},
            )

            return _error_response(
                request_id=request_id,
                code="INVALID_DOCUMENT",
                message=str(exc),
            )

        except PDFExtractionError as exc:
            logger.warning(
                "Analysis PDF extraction failed",
                extra={"error_code": "PDF_EXTRACTION_FAILED"},
            )

            return _error_response(
                request_id=request_id,
                code="PDF_EXTRACTION_FAILED",
                message=str(exc),
            )

        except ScreeningWorkflowError as exc:
            logger.warning(
                "Screening workflow could not complete",
                extra={"error_code": "SCREENING_FAILED"},
            )

            return _error_response(
                request_id=request_id,
                code="SCREENING_FAILED",
                message=str(exc),
            )

        except Exception:
            logger.exception(
                "Unexpected error while processing analysis request",
                extra={"error_code": "INTERNAL_ERROR"},
            )

            return _error_response(
                request_id=request_id,
                code="INTERNAL_ERROR",
                message=(
                    "An unexpected error occurred while processing "
                    "the screening request."
                ),
            )

        finally:
            request_id_var.reset(context_token)
