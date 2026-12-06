from __future__ import annotations

import time
import uuid

import grpc

from console.analysis.constants import (
    JOB_DESCRIPTION_DOCUMENT_ID,
    RESUME_DOCUMENT_ID,
)
from console.config import ConnectionConfig
from resumeranker.analysis.v1 import analysis_pb2, analysis_pb2_grpc


def call_analysis_service(
    config: ConnectionConfig,
    jd_pdf: bytes,
    resume_pdf: bytes,
    *,
    jd_filename: str = "job-description.pdf",
    resume_filename: str = "resume.pdf",
) -> tuple[analysis_pb2.AnalyzeResponse | None, str | None, str, float]:
    """Submit resume and job-description PDFs to the Screening service."""

    request_id = f"ui-{uuid.uuid4().hex}"

    request = analysis_pb2.AnalyzeRequest(
        request_id=request_id,
        documents=[
            analysis_pb2.InputDocument(
                id=RESUME_DOCUMENT_ID,
                role="resume",
                filename=resume_filename,
                media_type="application/pdf",
                content=resume_pdf,
            ),
            analysis_pb2.InputDocument(
                id=JOB_DESCRIPTION_DOCUMENT_ID,
                role="job_description",
                filename=jd_filename,
                media_type="application/pdf",
                content=jd_pdf,
            ),
        ],
    )

    start = time.perf_counter()

    try:
        with grpc.insecure_channel(config.address) as channel:
            stub = analysis_pb2_grpc.AnalysisEngineServiceStub(channel)
            response = stub.Analyze(
                request,
                timeout=config.timeout_seconds,
            )
    except grpc.RpcError as exc:
        elapsed_seconds = time.perf_counter() - start
        status_code = exc.code()
        code = status_code.name if status_code is not None else "UNKNOWN"
        details = exc.details() or "No additional details were provided."
        error = f"Could not communicate with the analysis service: [{code}] {details}"
        return None, error, request_id, elapsed_seconds

    elapsed_seconds = time.perf_counter() - start
    return response, None, request_id, elapsed_seconds
