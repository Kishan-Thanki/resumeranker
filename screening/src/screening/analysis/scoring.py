from __future__ import annotations

from collections.abc import Sequence

from .models import MatchStrength, RequirementMatch

MATCH_STRENGTH_POINTS: dict[MatchStrength, int] = {
    "strong": 100,
    "partial": 60,
    "weak": 25,
    "none": 0,
}


def calculate_match_score(
    matches: Sequence[RequirementMatch],
) -> int:
    """Calculate an equally weighted requirement-coverage score.

    Scores are rounded to the nearest integer, with half values rounded up.

    Raises:
        ValueError: If no requirement matches are supplied.
    """

    if not matches:
        raise ValueError("At least one requirement match is required.")

    total_points = sum(MATCH_STRENGTH_POINTS[match.match_strength] for match in matches)

    requirement_count = len(matches)

    return (2 * total_points + requirement_count) // (2 * requirement_count)
