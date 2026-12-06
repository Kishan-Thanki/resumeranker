"""HTTP routes for submitting ResumeRanker analyses."""

from __future__ import annotations

import logging
from dataclasses import asdict
from typing import Annotated

from fastapi import APIRouter, File, Form, Header, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from markdown_it import MarkdownIt

from console.analysis.errors import format_analysis_error
from console.application.workflow import AnalysisWorkflow
from console.config import load_default_connection
from console.legal import TERMS_MARKDOWN, TERMS_VERSION
from console.security.uploads import MAX_FILE_SIZE_BYTES, validate_pdf_bytes

router = APIRouter(prefix="/api")

logger = logging.getLogger(__name__)


def error_response(status: int, message: str) -> JSONResponse:
    """Return a consistent, user-facing API error."""

    return JSONResponse(
        status_code=status,
        content={"error": {"message": message}},
    )


async def read_pdf(upload: UploadFile, label: str) -> bytes:
    """Read an uploaded PDF with a bounded in-memory result."""

    if upload.content_type != "application/pdf":
        raise ValueError(f"{label} must be a PDF file.")

    content = await upload.read(MAX_FILE_SIZE_BYTES + 1)
    validate_pdf_bytes(content, label)
    return content


@router.get("/terms")
def get_terms() -> dict[str, str]:
    """Return the authoritative privacy notice with formatted HTML."""
    return {
        "version": TERMS_VERSION,
        "notice": TERMS_MARKDOWN,
        "html": MarkdownIt("commonmark", {"html": False}).render(TERMS_MARKDOWN),
    }


@router.post("/analyze")
async def analyze(
    request: Request,
    resume: Annotated[UploadFile, File()],
    job_description: Annotated[UploadFile, File()],
    terms_version: Annotated[str, Form()],
    consent: Annotated[
        str | None,
        Header(alias="X-ResumeRanker-Consent"),
    ] = None,
) -> JSONResponse:
    """Validate and forward an analysis request to Screening."""

    if consent != "accepted" or terms_version != TERMS_VERSION:
        return error_response(
            403,
            "Please read and accept the current terms before continuing.",
        )

    try:
        resume_pdf = await read_pdf(resume, "Resume")
        jd_pdf = await read_pdf(job_description, "Job description")
    except ValueError as exc:
        return error_response(400, str(exc))

    client_key = request.client.host if request.client else "unknown"
    allowed, retry_after, requires_check = request.app.state.rate_limiter.check(
        client_key
    )

    if not allowed:
        message = (
            "Repeated rate-limit violations were detected. "
            "Please wait for the cooldown period."
            if requires_check
            else "Too many analysis requests. Please try again later."
        )
        response = error_response(429, message)
        response.headers["Retry-After"] = str(max(1, int(retry_after) + 1))
        return response

    slots = request.app.state.analysis_slots

    if not slots.acquire(blocking=False):
        return error_response(
            503,
            "Another analysis is running. Please try again later.",
        )

    try:
        workflow = AnalysisWorkflow(load_default_connection())
        outcome = await run_in_threadpool(
            workflow.analyze,
            jd_pdf=jd_pdf,
            resume_pdf=resume_pdf,
            jd_filename=job_description.filename or "job-description.pdf",
            resume_filename=resume.filename or "resume.pdf",
        )
    except Exception:  # noqa: BLE001
        # HTTP boundary: never expose provider errors or document content.
        logger.error("Unexpected analysis workflow failure")
        return error_response(
            500,
            "An unexpected error occurred. Please try again later.",
        )
    finally:
        slots.release()

    if outcome.error is not None:
        _, message = format_analysis_error(outcome.error)
        return error_response(502, message)

    if outcome.result is None:
        return error_response(502, "The analysis service returned no report.")

    return JSONResponse(
        content={"result": asdict(outcome.result)},
    )
