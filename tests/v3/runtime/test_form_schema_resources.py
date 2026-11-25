"""Shipped locales cover labels derived from every editable form schema."""

import json
from pathlib import Path

import pytest

from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.form_schema import (
    FieldPresentation,
    SchemaReferences,
    form_schema,
)
from custom_components.heima.v3.runtime.fusion_staging import FactRef

KINDS = (
    "room",
    "opening",
    "zone",
    "zone_role_binding",
    "person",
    "sensor",
    "fusion_rule",
    "actuator",
    "guard_profile",
    "declared_context_source",
    "guest_stay_defaults",
)
GENERIC_VARIANTS = {"null", "value", "boolean", "string", "number"}
ROOT = Path(__file__).resolve().parents[3]


def _keys(
    fields: tuple[FieldPresentation, ...], parent: str = "", fixed: frozenset[str] = frozenset()
) -> set[str]:
    keys: set[str] = set()
    for field in fields:
        name = field.field_path.rsplit("/", 1)[-1] or parent
        if name in fixed:
            continue
        keys.add(f"field.{name}")
        if field.widget == "choice":
            for value in field.choices or ():
                if field.reference is None or (name == "other_side" and value == "outside"):
                    key = f"choice.{name}.{value}"
                    keys.add(key)
                    if name in {"channels", "capability_id"}:
                        keys.add(f"{key}.help")
        if field.item_fields:
            keys.update(_keys(field.item_fields, name))
        for variant in field.variants or ():
            key = (
                f"variant.{variant.variant}"
                if variant.variant in GENERIC_VARIANTS
                else f"variant.{name}.{variant.variant}"
            )
            keys.add(key)
            if variant.variant not in GENERIC_VARIANTS:
                keys.add(f"{key}.help")
            if variant.item_fields:
                keys.update(_keys(variant.item_fields, name, frozenset(variant.match)))
    return keys


@pytest.mark.spec("CA4-216/S1")
@pytest.mark.spec("CA4-216/S2")
@pytest.mark.spec("CA4-216/S6")
@pytest.mark.spec("CA4-216/S7")
@pytest.mark.spec("CA4-216/S8")
@pytest.mark.spec("CA4-216/S9")
@pytest.mark.spec("CA4-216/S10")
@pytest.mark.spec("CA4-216/S11")
@pytest.mark.parametrize("locale", ("en", "it"))
def test_form_schema_label_resources_cover_every_reachable_key(locale: str) -> None:
    resources = json.loads((ROOT / "frontend" / "locales" / f"{locale}.json").read_text())
    refs = SchemaReferences(
        room_ids=("test_room",),
        zone_ids=("test_zone",),
        opening_ids=("test_opening",),
        fact_types=("test.fact",),
        fact_refs=(FactRef("test.fact", Location("room", room_id="test_room")),),
    )
    keys: set[str] = set()
    for kind in KINDS:
        schema = form_schema(kind, refs)
        keys.update(_keys(schema.fields))
        for template in schema.templates:
            keys.add(f"template.{template.template_id}")
            if template.question is not None:
                assert template.question == f"question.{template.template_id}"
                keys.add(template.question)
    keys.add("choice.previous_cycle.true")
    missing = sorted(key for key in keys if not resources.get(key))
    assert not missing, f"{locale} missing: {missing}"
