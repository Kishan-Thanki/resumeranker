from __future__ import annotations

from console.analysis.metrics import (
    build_requirement_metrics,
    requirement_is_matched,
)
from console.analysis.models import RequirementResult, SectionResult


def _requirement(
    strength: str,
    *,
    matched: bool,
    jd_count: int = 0,
    resume_count: int = 0,
) -> RequirementResult:
    from console.analysis.models import Evidence

    return RequirementResult(
        id=f"requirement-{strength}",
        requirement="Python experience",
        note="",
        match_strength=strength,
        priority="required",
        matched=matched,
        jd_evidence=tuple(
            Evidence(document_id="job-description", text="JD evidence")
            for _ in range(jd_count)
        ),
        resume_evidence=tuple(
            Evidence(document_id="resume", text="Resume evidence")
            for _ in range(resume_count)
        ),
    )


def test_requirement_is_matched() -> None:
    requirement = _requirement("strong", matched=True)

    assert requirement_is_matched(requirement) is True


def test_requirement_is_not_matched() -> None:
    requirement = _requirement("none", matched=False)

    assert requirement_is_matched(requirement) is False


def test_build_metrics_for_all_match_strengths() -> None:
    section = SectionResult(
        id="skills",
        label="Skills",
        score=46,
        review="Mixed alignment.",
        requirements=(
            _requirement("strong", matched=True, jd_count=1, resume_count=2),
            _requirement("partial", matched=True, jd_count=1, resume_count=1),
            _requirement("weak", matched=False, jd_count=1),
            _requirement("none", matched=False),
        ),
    )

    metrics = build_requirement_metrics([section])

    assert metrics == {
        "total": 4,
        "matched": 2,
        "strong": 1,
        "partial": 1,
        "weak": 1,
        "none": 1,
        "jd_evidence": 3,
        "resume_evidence": 3,
    }


def test_build_metrics_with_no_sections() -> None:
    metrics = build_requirement_metrics([])

    assert metrics == {
        "total": 0,
        "matched": 0,
        "strong": 0,
        "partial": 0,
        "weak": 0,
        "none": 0,
        "jd_evidence": 0,
        "resume_evidence": 0,
    }


def test_build_metrics_across_multiple_sections() -> None:
    sections = (
        SectionResult(
            id="skills",
            label="Skills",
            score=100,
            review="Strong.",
            requirements=(_requirement("strong", matched=True),),
        ),
        SectionResult(
            id="experience",
            label="Experience",
            score=0,
            review="No match.",
            requirements=(_requirement("none", matched=False),),
        ),
    )

    metrics = build_requirement_metrics(sections)

    assert metrics["total"] == 2
    assert metrics["matched"] == 1
    assert metrics["strong"] == 1
    assert metrics["none"] == 1
