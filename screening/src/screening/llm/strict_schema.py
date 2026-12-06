"""Normalize Pydantic schemas for strict structured outputs."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel

_SUPPORTED_SCHEMA_KEYS = frozenset(
    {
        "type",
        "properties",
        "required",
        "additionalProperties",
        "items",
        "enum",
        "anyOf",
        "$defs",
        "$ref",
        "description",
    }
)


def build_strict_json_schema(
    response_model: type[BaseModel],
) -> dict[str, Any]:
    """Build a strict schema while retaining Pydantic validation locally."""

    schema = _normalize_schema(response_model.model_json_schema())

    if not isinstance(schema, dict):
        raise TypeError("The generated JSON Schema must be an object.")

    return schema


def _normalize_schema(node: Any) -> Any:
    """Keep supported keywords and close every object definition."""

    if isinstance(node, list):
        return [_normalize_schema(item) for item in node]

    if not isinstance(node, dict):
        return node

    normalized: dict[str, Any] = {}

    for key, value in node.items():
        if key not in _SUPPORTED_SCHEMA_KEYS:
            continue

        if key in {"properties", "$defs"} and isinstance(value, dict):
            normalized[key] = {
                name: _normalize_schema(schema) for name, schema in value.items()
            }
        else:
            normalized[key] = _normalize_schema(value)

    properties = normalized.get("properties")

    if isinstance(properties, dict):
        normalized["required"] = list(properties)
        normalized["additionalProperties"] = False

    return normalized
