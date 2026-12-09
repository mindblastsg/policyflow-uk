import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator
from pydantic import ValidationError
from referencing import Registry, Resource

from policyflow.models import AssertionKind, EntityRef, PolicyEvent, SourceClass


ROOT = Path(__file__).parents[1]
SCHEMAS = ROOT / "schemas"


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _registry(*schemas: dict) -> Registry:
    return Registry().with_resources(
        [(schema["$id"], Resource.from_contents(schema)) for schema in schemas]
    )


def test_schema_directory_holds_flow_contracts_only() -> None:
    names = sorted(path.name for path in SCHEMAS.glob("*.json"))
    assert names == [
        "entity_ref.schema.json",
        "event.schema.json",
        "flow.schema.json",
    ]


def test_flow_states_do_not_include_enforcement() -> None:
    flow_schema = _load(SCHEMAS / "flow.schema.json")
    states = flow_schema["properties"]["status"]["enum"]
    assert "ENFORCEMENT" not in states
    assert "enforcement" not in states


def test_entity_ref_is_only_an_id_and_a_scheme() -> None:
    schema = _load(SCHEMAS / "entity_ref.schema.json")
    validator = Draft202012Validator(schema)

    validator.validate({"id": "fca", "scheme": "policygraph"})
    with pytest.raises(ValidationError):
        EntityRef(id="fca", scheme="policygraph", name="Financial Conduct Authority")
    errors = list(
        validator.iter_errors(
            {
                "entity_id": "fca",
                "entity_type": "institution",
                "name": "Financial Conduct Authority",
            }
        )
    )
    assert errors


def test_synthetic_flow_fixture_validates_against_v01_schemas() -> None:
    fixture = _load(
        ROOT / "data" / "examples" / "synthetic-financial-policy-flow" / "example.json"
    )
    flow_schema = _load(SCHEMAS / "flow.schema.json")
    event_schema = _load(SCHEMAS / "event.schema.json")
    entity_ref_schema = _load(SCHEMAS / "entity_ref.schema.json")
    registry = _registry(flow_schema, event_schema, entity_ref_schema)

    Draft202012Validator.check_schema(flow_schema)
    Draft202012Validator.check_schema(event_schema)
    Draft202012Validator.check_schema(entity_ref_schema)

    Draft202012Validator(flow_schema, registry=registry).validate(fixture["flow"])
    for event in fixture["events"]:
        Draft202012Validator(event_schema, registry=registry).validate(event)


def test_event_model_with_entity_ref_matches_schema() -> None:
    event_schema = _load(SCHEMAS / "event.schema.json")
    entity_ref_schema = _load(SCHEMAS / "entity_ref.schema.json")
    registry = _registry(event_schema, entity_ref_schema)
    event = PolicyEvent(
        event_id="evt_test",
        event_type="source_item_detected",
        observed_at=datetime(2026, 8, 14, 12, 0, tzinfo=UTC),
        source_class=SourceClass.FORMAL_PROCESS,
        evidence_refs=["obs_test"],
        assertion_kind=AssertionKind.SOURCE,
        actor=EntityRef(id="fca", scheme="policygraph"),
        affected_entities=[EntityRef(id="549300EXAMPLELEI1234", scheme="lei")],
    )

    Draft202012Validator(event_schema, registry=registry).validate(
        event.model_dump(mode="json")
    )
