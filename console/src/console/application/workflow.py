from __future__ import annotations

from console.analysis.client import call_analysis_service
from console.analysis.mapper import map_analysis_response
from console.analysis.models import AnalysisServiceError
from console.application.models import AnalysisMetadata, AnalysisOutcome
from console.config import ConnectionConfig


class AnalysisWorkflow:
    """Coordinate a complete analysis request through the Screening service."""

    def __init__(self, connection: ConnectionConfig) -> None:
        self._connection = connection

    def analyze(
        self,
        *,
        jd_pdf: bytes,
        resume_pdf: bytes,
        jd_filename: str = "job-description.pdf",
        resume_filename: str = "resume.pdf",
    ) -> AnalysisOutcome:
        """Submit documents and return a mapped analysis outcome."""

        response, grpc_error, request_id, elapsed_seconds = call_analysis_service(
            self._connection,
            jd_pdf,
            resume_pdf,
            jd_filename=jd_filename,
            resume_filename=resume_filename,
        )

        metadata = AnalysisMetadata(
            request_id=request_id,
            elapsed_seconds=elapsed_seconds,
        )

        if grpc_error is not None:
            return AnalysisOutcome(
                result=None,
                error=AnalysisServiceError(
                    code="GRPC_ERROR",
                    message=grpc_error,
                    retryable=False,
                ),
                metadata=metadata,
            )

        if response is None:
            return AnalysisOutcome(
                result=None,
                error=AnalysisServiceError(
                    code="INTERNAL_ERROR",
                    message="The analysis service returned no response.",
                    retryable=False,
                ),
                metadata=metadata,
            )

        mapped_result = map_analysis_response(response)

        if isinstance(mapped_result, AnalysisServiceError):
            return AnalysisOutcome(
                result=None,
                error=mapped_result,
                metadata=metadata,
            )

        return AnalysisOutcome(
            result=mapped_result,
            error=None,
            metadata=metadata,
        )
