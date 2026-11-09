from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass

from screening.analysis.evaluation import SectionEvaluator
from screening.analysis.extraction import AnalysisExtractor
from screening.analysis.matching import RequirementMatcher
from screening.analysis.models import AnalysisReport
from screening.analysis.reporting import ReportGenerator
from screening.analysis.verification import verify_extractions
from screening.llm.interfaces import StructuredLLM
from screening.sanitization.pipeline import sanitize_document
from screening.sanitization.validation import validate_documents

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class RedactedDocuments:
    """Contains the redacted text of both input documents."""

    resume_text: str
    job_description_text: str


class ScreeningWorkflowError(RuntimeError):
    """Raised when the screening workflow cannot produce a valid report."""


def prepare_documents_for_analysis(
    *,
    resume_pdf: bytes,
    job_description_pdf: bytes,
) -> RedactedDocuments:
    """Validate and sanitize both input documents."""

    validate_documents(
        resume_pdf=resume_pdf,
        job_description_pdf=job_description_pdf,
    )

    resume_text = sanitize_document(resume_pdf, "Resume")
    job_description_text = sanitize_document(
        job_description_pdf,
        "Job description",
    )

    return RedactedDocuments(
        resume_text=resume_text,
        job_description_text=job_description_text,
    )


class ScreeningWorkflow:
    """Orchestrate the complete resume screening workflow."""

    def __init__(self, llm: StructuredLLM) -> None:
        self._extractor = AnalysisExtractor(llm)
        self._matcher = RequirementMatcher(llm)
        self._evaluator = SectionEvaluator(llm)
        self._report_generator = ReportGenerator(llm)

    async def analyze(
        self,
        *,
        resume_pdf: bytes,
        job_description_pdf: bytes,
    ) -> AnalysisReport:
        """Execute the complete resume screening workflow.

        Processing stages:

        1. Validate, extract and redact both documents.
        2. Extract structured job requirements and resume claims.
        3. Verify extracted evidence against the original redacted texts.
        4. Match candidate claims against job requirements.
        5. Evaluate the resulting screening sections.
        6. Generate the final analysis report.

        Synchronous PDF and PII processing runs in a worker thread so
        it does not block the asynchronous gRPC event loop.
        """

        logger.info("Starting resume screening")

        documents = await asyncio.to_thread(
            prepare_documents_for_analysis,
            resume_pdf=resume_pdf,
            job_description_pdf=job_description_pdf,
        )

        logger.info("Document preparation completed")

        requirements, claims = await asyncio.gather(
            self._extractor.extract_requirements(
                documents.job_description_text,
            ),
            self._extractor.extract_claims(
                documents.resume_text,
            ),
        )

        logger.info("Structured extraction completed")

        verified = verify_extractions(
            requirements=requirements,
            claims=claims,
            job_description_text=documents.job_description_text,
            resume_text=documents.resume_text,
        )

        logger.info("Evidence verification completed")

        if not verified.job_description.requirements:
            raise ScreeningWorkflowError(
                "No verifiable job requirements could be extracted "
                "from the job description."
            )

        if verified.rejected_requirement_count:
            logger.warning(
                "Some extracted job requirements had invalid evidence",
            )

        if verified.rejected_claim_count:
            logger.warning(
                "Some extracted resume claims had invalid evidence",
            )

        matches = await self._matcher.match(
            requirements=verified.job_description,
            claims=verified.resume,
        )

        logger.info("Requirement matching completed")

        sections = await self._evaluator.evaluate(matches)

        if not sections:
            raise ScreeningWorkflowError("No screening sections could be evaluated.")

        logger.info("Section evaluation completed")

        report = await self._report_generator.generate(sections)

        logger.info("Resume screening completed")

        return report
