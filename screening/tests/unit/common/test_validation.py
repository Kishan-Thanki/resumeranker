from __future__ import annotations

import pytest

from screening.common.validation import (
    require_non_empty_prompt_str,
    require_sequence,
)


def test_require_non_empty_prompt_str_valid() -> None:
    assert require_non_empty_prompt_str("hello", "Prompt") == "hello"
    assert require_non_empty_prompt_str("  hello  ", "Prompt") == "  hello  "


def test_require_non_empty_prompt_str_invalid() -> None:
    with pytest.raises(ValueError, match="System prompt cannot be empty."):
        require_non_empty_prompt_str("", "System prompt")

    with pytest.raises(ValueError, match="System prompt cannot be empty."):
        require_non_empty_prompt_str("   ", "System prompt")

    with pytest.raises(ValueError, match="User prompt cannot be empty."):
        require_non_empty_prompt_str(None, "User prompt")

    with pytest.raises(ValueError, match="User prompt cannot be empty."):
        require_non_empty_prompt_str(123, "User prompt")


def test_require_sequence_valid() -> None:
    items = [1, 2, 3]
    assert require_sequence(items, "Items", expected_type_name="int") == items

    tup = (1, 2)
    assert require_sequence(tup, "Items", expected_type_name="int") == tup


def test_require_sequence_invalid() -> None:
    with pytest.raises(
        TypeError,
        match="Matches must be a sequence of RequirementMatch objects.",
    ):
        require_sequence("string", "Matches", expected_type_name="RequirementMatch")

    with pytest.raises(
        TypeError,
        match="Matches must be a sequence of RequirementMatch objects.",
    ):
        require_sequence(b"bytes", "Matches", expected_type_name="RequirementMatch")

    with pytest.raises(
        TypeError,
        match="Matches must be a sequence of RequirementMatch objects.",
    ):
        require_sequence(12345, "Matches", expected_type_name="RequirementMatch")
