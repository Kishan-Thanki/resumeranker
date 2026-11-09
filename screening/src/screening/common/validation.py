from __future__ import annotations

from collections.abc import Sequence
from typing import Any, TypeVar

T = TypeVar("T")


def require_non_empty_prompt_str(value: Any, name: str) -> str:
    """Validate that prompt string is a valid non-empty string."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} cannot be empty.")
    return value


def require_sequence(
    value: Any,
    name: str,
    *,
    expected_type_name: str,
) -> Sequence[Any]:
    """Validate that value is a Sequence and not a string or bytes."""
    if isinstance(value, (str, bytes)) or not isinstance(value, Sequence):
        raise TypeError(f"{name} must be a sequence of {expected_type_name} objects.")
    return value
