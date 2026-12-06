from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from screening.llm.strict_schema import (
    _SUPPORTED_SCHEMA_KEYS,
    build_strict_json_schema,
)


class Contact(BaseModel):
    value: str = Field(min_length=1, max_length=40)
    location: str | None = None


class ExampleResponse(BaseModel):
    contact: Contact
    skills: list[str]


def _assert_strict_objects(node: Any) -> None:
    if isinstance(node, list):
        for item in node:
            _assert_strict_objects(item)
        return

    if not isinstance(node, dict):
        return

    assert set(node).issubset(_SUPPORTED_SCHEMA_KEYS)

    properties = node.get("properties")
    if isinstance(properties, dict):
        assert node["required"] == list(properties)
        assert node["additionalProperties"] is False

        for property_schema in properties.values():
            _assert_strict_objects(property_schema)

    definitions = node.get("$defs")
    if isinstance(definitions, dict):
        for definition in definitions.values():
            _assert_strict_objects(definition)

    if "items" in node:
        _assert_strict_objects(node["items"])

    if "anyOf" in node:
        _assert_strict_objects(node["anyOf"])


def test_build_strict_json_schema() -> None:
    schema = build_strict_json_schema(ExampleResponse)

    assert schema["type"] == "object"
    assert schema["required"] == ["contact", "skills"]
    assert schema["additionalProperties"] is False

    contact_schema = schema["$defs"]["Contact"]

    assert contact_schema["required"] == ["value", "location"]
    assert contact_schema["additionalProperties"] is False
    assert "anyOf" in contact_schema["properties"]["location"]

    _assert_strict_objects(schema)


def test_build_strict_json_schema_does_not_mutate_pydantic_schema() -> None:
    original = ExampleResponse.model_json_schema()
    original_copy = ExampleResponse.model_json_schema()

    build_strict_json_schema(ExampleResponse)

    assert original == original_copy


def test_rejects_non_object_generated_schema(
    monkeypatch,
) -> None:
    from typing import cast

    monkeypatch.setattr(
        ExampleResponse,
        "model_json_schema",
        cast(Any, classmethod(lambda cls: [])),
    )

    import pytest

    with pytest.raises(TypeError, match="must be an object"):
        build_strict_json_schema(ExampleResponse)
