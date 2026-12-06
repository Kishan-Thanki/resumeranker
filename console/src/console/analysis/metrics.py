from __future__ import annotations

from collections.abc import Sequence

from console.analysis.models import RequirementResult, SectionResult


def requirement_is_matched(requirement: RequirementResult) -> bool:
    """Return the match status supplied by the Screening service."""

    return requirement.matched


def build_requirement_metrics(
    sections: Sequence[SectionResult],
) -> dict[str, int]:
    """Calculate presentation metrics from evaluated screening sections."""

    metrics = {
        "total": 0,
        "matched": 0,
        "strong": 0,
        "partial": 0,
        "weak": 0,
        "none": 0,
        "jd_evidence": 0,
        "resume_evidence": 0,
    }

    for section in sections:
        for requirement in section.requirements:
            metrics["total"] += 1
            metrics[requirement.match_strength] += 1

            if requirement_is_matched(requirement):
                metrics["matched"] += 1

            metrics["jd_evidence"] += len(requirement.jd_evidence)
            metrics["resume_evidence"] += len(requirement.resume_evidence)

    return metrics
