"""Regression tests for LLM-generated section review lengths."""

from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from screening.analysis.evaluation import _SectionReviewOutput


def test_long_review_is_shortened() -> None:
    response = {
        "sections": [
            {"id": "skills", "review": "A" * 600},
        ]
    }

    result = _SectionReviewOutput.model_validate_json(json.dumps(response))

    review = result.sections[0].review

    assert len(review) == 400
    assert review.endswith("...")


def test_valid_review_remains_unchanged() -> None:
    result = _SectionReviewOutput.model_validate(
        {
            "sections": [
                {"id": "skills", "review": "Evidence-supported match."},
            ]
        }
    )

    assert result.sections[0].review == "Evidence-supported match."


@pytest.mark.parametrize("review", ["", None, 123])
def test_invalid_reviews_still_fail(review: object) -> None:
    with pytest.raises(ValidationError):
        _SectionReviewOutput.model_validate(
            {
                "sections": [
                    {"id": "skills", "review": review},
                ]
            }
        )
