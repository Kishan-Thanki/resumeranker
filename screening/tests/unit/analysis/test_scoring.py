# =============================================================================
# AI-ASSISTED TEST FILE
# Generated with AI coding assistance.
# Do not modify directly. Update the corresponding test-generation instructions
# and regenerate this file when changes are required.
# =============================================================================

from __future__ import annotations

import pytest

from screening.analysis.models import (
    Evidence,
    MatchStrength,
    RequirementMatch,
)
from screening.analysis.scoring import (
    MATCH_STRENGTH_POINTS,
    calculate_match_score,
)


def _make_match(
    match_strength: MatchStrength,
    *,
    identifier: str = "requirement-0001",
) -> RequirementMatch:
    """Create a requirement match for scoring tests."""

    return RequirementMatch(
        id=identifier,
        section="skills",
        requirement="Python",
        priority="required",
        jd_evidence=Evidence(
            text="Strong Python experience is required.",
        ),
        match_strength=match_strength,
        resume_evidence=[],
        note=None,
    )


@pytest.mark.parametrize(
    ("match_strength", "expected_points"),
    [
        ("strong", 100),
        ("partial", 60),
        ("weak", 25),
        ("none", 0),
    ],
)
def test_match_strength_points(
    match_strength: MatchStrength,
    expected_points: int,
) -> None:
    """Verify the configured points for every match strength."""

    assert MATCH_STRENGTH_POINTS[match_strength] == expected_points


@pytest.mark.parametrize(
    ("match_strength", "expected_score"),
    [
        ("strong", 100),
        ("partial", 60),
        ("weak", 25),
        ("none", 0),
    ],
)
def test_calculate_match_score_for_single_requirement(
    match_strength: MatchStrength,
    expected_score: int,
) -> None:
    """A single requirement should receive its configured score."""

    matches = [_make_match(match_strength)]

    assert calculate_match_score(matches) == expected_score


def test_calculate_match_score_for_multiple_requirements() -> None:
    """Calculate the equally weighted average of requirement scores."""

    matches = [
        _make_match("strong", identifier="requirement-0001"),
        _make_match("partial", identifier="requirement-0002"),
        _make_match("weak", identifier="requirement-0003"),
        _make_match("none", identifier="requirement-0004"),
    ]

    assert calculate_match_score(matches) == 46


def test_calculate_match_score_rounds_half_up() -> None:
    """Half values should be rounded up to the nearest integer."""

    matches = [
        _make_match("strong", identifier="requirement-0001"),
        _make_match("weak", identifier="requirement-0002"),
    ]

    # (100 + 25) / 2 = 62.5
    assert calculate_match_score(matches) == 63


def test_calculate_match_score_is_independent_of_order() -> None:
    """Changing requirement order should not change the score."""

    matches = [
        _make_match("strong", identifier="requirement-0001"),
        _make_match("partial", identifier="requirement-0002"),
        _make_match("weak", identifier="requirement-0003"),
    ]

    assert calculate_match_score(matches) == calculate_match_score(
        list(reversed(matches)),
    )


def test_calculate_match_score_rejects_empty_matches() -> None:
    """Scoring without evaluated requirements should fail."""

    with pytest.raises(
        ValueError,
        match="At least one requirement match is required",
    ):
        calculate_match_score([])
