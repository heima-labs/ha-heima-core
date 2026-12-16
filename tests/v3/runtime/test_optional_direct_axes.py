"""CA4-247 optional direct axes on a routine Reaction."""

import asyncio
import copy
import json
from datetime import UTC, datetime
from sqlite3 import connect
from types import SimpleNamespace

import pytest

pytestmark = pytest.mark.usefixtures("fast_room_exit")

from custom_components.heima.v3.adapters.ha.active_cycle import HAActiveCycle
from custom_components.heima.v3.adapters.ha.startup import start_ha_runtime
from custom_components.heima.v3.contracts.fact_value_contract import FactValueContract
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.change_set_staging import decode_change_set
from custom_components.heima.v3.runtime.fact_consumer_impact import ProducerValueSignature
from custom_components.heima.v3.runtime.form_schema import ProducerRequirement, plain
from custom_components.heima.v3.runtime.object_definition_fingerprint import (
    object_definition_fingerprint,
)
from custom_components.heima.v3.runtime.reaction_authority import (
    ReactionAuthorityState,
    ReactionIdentity,
    freeze_reaction_authority,
)
from custom_components.heima.v3.runtime.reaction_consumer_impact import _optional_axis_impact
from custom_components.heima.v3.runtime.reaction_descriptors import ROUTINE_ACTUATION_BUNDLE
from custom_components.heima.v3.runtime.routine_decision import load_routine_plans
from custom_components.heima.v3.runtime.staging_error import StagingError, StagingWarning
from tests.v3.support.active_cycle_writer import drain, run_cycle
from tests.v3.support.first_start_builders import (
    routine_change_set,
    sample_states,
    stage_first_start_change_set,
    stage_first_start_preview,
)
from tests.v3.support.no_bus_control import NoBusControlIngress
from tests.v3.support.occupancy_builders import hysteresis_edit, numeric_sensor_edit
from tests.v3.support.successor_builders import staging_failure_tuple, successor_preview

CASA = {"scope": "casa", "room_id": None, "zone_id": None, "room_ids": None}
ROOM = {"scope": "room", "room_id": "living", "zone_id": None, "room_ids": None}


def _case(axis="quiet_hours", bucket=False, power=True):
    change_set = routine_change_set(power=power)
    sensor = copy.deepcopy(
        next(
            edit
            for edit in change_set["edits"]
            if edit["object_kind"] == "sensor" and edit["object_id"] == "motion"
        )
    )
    sensor["object_id"] = axis
    payload = sensor["payload"]
    payload["sensor_id"] = axis
    payload["fact_type"] = f"{axis}.active"
    payload["where"] = CASA if axis == "quiet_hours" else ROOM
    entity_id = f"binary_sensor.{axis}" if axis == "quiet_hours" else "input_boolean.privacy"
    payload["binding"]["entity_id"] = entity_id
    payload["physical_evidence_admission"] = None
    payload["physical_evidence_vacancy"] = None
    payload["correlation_group"] = None
    change_set["edits"].append(sensor)
    reaction = next(edit for edit in change_set["edits"] if edit["object_kind"] == "reaction")
    reaction["payload"]["canonical_descriptor_configuration"]["canonical_envelope"] = {
        "axes": [{"slot_id": axis, "partition_id": "boolean.v1", "value_kind": "categorical"}],
        "supported_cells": [
            {
                "axis_values": [{"kind": "boolean", "value": bucket}],
                "support": None,
                "calibrated": None,
            }
        ],
    }
    change_set["edits"].sort(
        key=lambda edit: (edit["owner_layer"], edit["object_kind"], edit["object_id"])
    )
    prior = sample_states()
    state = SimpleNamespace(state="off", attributes={}, last_reported=datetime.now(UTC))
    states = SimpleNamespace(get=lambda entity: state if entity == entity_id else prior.get(entity))
    return change_set, states


def _stage(change_set, states):
    decoded = decode_change_set(change_set)
    registry = stage_first_start_change_set(change_set, area_names={}, states=states)
    return stage_first_start_preview(registry, layer5_edits=decoded.layer5_edits)


def _sibling_case(*, first_axis=True, second_bucket=None, different_trigger=False, power=True):
    change_set, states = _case("quiet_hours", False, power)
    first = next(edit for edit in change_set["edits"] if edit["object_kind"] == "reaction")
    first["payload"]["display_name"] = "Main lights"
    if not first_axis:
        first["payload"]["canonical_descriptor_configuration"]["canonical_envelope"] = {
            "axes": [],
            "supported_cells": [{"axis_values": [], "support": None, "calibrated": None}],
        }
    second = copy.deepcopy(first)
    second["object_id"] = "sibling"
    second["payload"]["reaction_id"] = "sibling"
    second["payload"]["display_name"] = "Other lights"
    if second_bucket is not None:
        second["payload"]["canonical_descriptor_configuration"]["canonical_envelope"] = (
            copy.deepcopy(
                next(edit for edit in _case()[0]["edits"] if edit["object_kind"] == "reaction")[
                    "payload"
                ]["canonical_descriptor_configuration"]["canonical_envelope"]
            )
        )
        second["payload"]["canonical_descriptor_configuration"]["canonical_envelope"][
            "supported_cells"
        ][0]["axis_values"][0]["value"] = second_bucket
    if different_trigger:
        trigger = second["payload"]["canonical_descriptor_configuration"]["trigger"]
        trigger["from_value"], trigger["to_value"] = "present", "absent"
    change_set["edits"].append(second)
    change_set["edits"].sort(
        key=lambda edit: (edit["owner_layer"], edit["object_kind"], edit["object_id"])
    )
    return change_set, states


@pytest.mark.spec("CA4-247/S9")
@pytest.mark.spec("CA4-247/S27")
def test_sibling_without_axis_warns_each_edited_reaction():
    change_set, states = _sibling_case(first_axis=False, second_bucket=False)
    warnings = _stage(change_set, states).warnings
    assert [warning.as_dict() for warning in warnings] == [
        {
            "owner_layer": "layer5",
            "object_kind": "reaction",
            "object_id": owner,
            "field_path": "/canonical_envelope",
            "code": "overlap",
            "params": {"reference_kind": "reaction", "reference_id": other},
        }
        for owner, other in [("living_lights", "sibling"), ("sibling", "living_lights")]
    ]


@pytest.mark.spec("CA4-247/S27")
@pytest.mark.asyncio
async def test_overlap_warning_does_not_block_commit(tmp_path):
    runtime = await start_ha_runtime(tmp_path / "overlap.sqlite3")
    change_set, states = _sibling_case(first_axis=False, second_bucket=False)
    preview = _stage(change_set, states)
    assert len(preview.warnings) == 2
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="overlap-install",
        change_set_fingerprint="overlap-edits",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    assert {
        plan.reaction_id for plan in load_routine_plans(runtime.active_composition.records[3])
    } == {"living_lights", "sibling"}


@pytest.mark.spec("CA4-247/S10")
def test_different_trigger_has_no_overlap_warning():
    change_set, states = _sibling_case(
        first_axis=False, second_bucket=False, different_trigger=True
    )
    assert _stage(change_set, states).warnings == ()


@pytest.mark.spec("CA4-247/S32")
def test_identical_safe_targets_have_no_overlap_warning():
    change_set, states = _sibling_case(first_axis=False, power=False)
    assert _stage(change_set, states).warnings == ()


@pytest.mark.spec("CA4-247/S33")
def test_different_target_keeps_overlap_warning():
    change_set, states = _sibling_case(first_axis=False, power=False)
    sibling = next(edit for edit in change_set["edits"] if edit["object_id"] == "sibling")
    sibling["payload"]["canonical_descriptor_configuration"]["bundle"][0]["parameters"]["power"] = (
        True
    )
    assert len(_stage(change_set, states).warnings) == 2


@pytest.mark.spec("CA4-247/S21")
def test_descriptor_projects_axis_buckets_scopes_and_boolean_requirement():
    axes = ROUTINE_ACTUATION_BUNDLE.admin_projection()["optional_direct_axes"]
    assert [axis["slot_id"] for axis in axes] == ["quiet_hours", "privacy"]
    assert [axis["buckets"] for axis in axes] == [
        [
            {"kind": "boolean", "value": value, "label_key": f"when.{slot}.{str(value).lower()}"}
            for value in (True, False)
        ]
        for slot in ("quiet_hours", "privacy")
    ]
    assert [axis["legal_subject_scopes"] for axis in axes] == [["room", "zone", "casa"], ["room"]]
    assert [axis["producer_requirement"] for axis in axes] == [
        plain(
            ProducerRequirement(
                "quiet_hours.active", FactValueContract(kind="boolean"), frozenset({"casa"}), None
            )
        ),
        plain(
            ProducerRequirement(
                "privacy.active", FactValueContract(kind="boolean"), frozenset({"room"}), None
            )
        ),
    ]


@pytest.mark.spec("CA4-247/S20")
def test_variant_with_unchecked_bucket_stages_with_overlap_warning():
    change_set, states = _sibling_case(first_axis=False, second_bucket=True)
    assert len(_stage(change_set, states).warnings) == 2


@pytest.mark.spec("CA4-247/S20")
def test_complementary_bucket_variants_are_disjoint():
    change_set, states = _sibling_case(second_bucket=True)
    assert _stage(change_set, states).warnings == ()


@pytest.mark.spec("CA4-247/S28")
def test_warning_and_error_codes_are_disjoint():
    with pytest.raises(ValueError, match="Overlap is a warning"):
        StagingError("layer5", "reaction", "a", "/canonical_envelope", "overlap")
    with pytest.raises(ValueError, match="Invalid staging warning"):
        StagingWarning("layer5", "reaction", "a", "/canonical_envelope", "conflict", {})
    with pytest.raises(ValueError, match="Invalid staging warning"):
        StagingWarning("layer5", "reaction", "a", "/canonical_envelope", "overlap", {})


@pytest.mark.spec("CA4-247/S12")
@pytest.mark.parametrize(
    ("included", "new_contract", "expected"),
    [
        (True, None, "breaking"),
        (True, FactValueContract("categorical", ("no", "yes")), "breaking"),
        (True, FactValueContract("boolean"), None),
        (False, None, None),
    ],
)
def test_bootstrap_optional_axis_producer_contract(included, new_contract, expected):
    key = ("quiet_hours.active", Location("casa"))
    old = {key: ProducerValueSignature(FactValueContract("boolean"), "same")}
    new = {key: ProducerValueSignature(new_contract, "same")} if new_contract else {}
    result = _optional_axis_impact(key, old, new, frozenset()) if included else None
    assert result == expected


@pytest.mark.spec("CA4-247/S16")
@pytest.mark.parametrize("axis", ["quiet_hours", "privacy"])
def test_boolean_sensor_supports_optional_axis(axis):
    change_set, states = _case(axis)
    plans = load_routine_plans(_stage(change_set, states).records[3])
    assert plans[0].optional_direct_axes[0].slot_id == axis
    assert plans[0].optional_direct_axes[0].selected_bucket is False


@pytest.mark.spec("CA4-247/S1")
@pytest.mark.spec("CA4-247/S16")
def test_two_optional_axes_use_canonical_product_order():
    change_set, _ = _case("quiet_hours", bucket=True)
    privacy_set, _ = _case("privacy", bucket=False)
    privacy = next(edit for edit in privacy_set["edits"] if edit["object_id"] == "privacy")
    change_set["edits"].append(privacy)
    change_set["edits"].sort(
        key=lambda edit: (edit["owner_layer"], edit["object_kind"], edit["object_id"])
    )
    envelope = next(edit for edit in change_set["edits"] if edit["object_kind"] == "reaction")[
        "payload"
    ]["canonical_descriptor_configuration"]["canonical_envelope"]
    envelope["axes"].append(
        {"slot_id": "privacy", "partition_id": "boolean.v1", "value_kind": "categorical"}
    )
    envelope["supported_cells"][0]["axis_values"].append({"kind": "boolean", "value": False})
    prior = sample_states()
    state = SimpleNamespace(state="off", attributes={}, last_reported=datetime.now(UTC))
    states = SimpleNamespace(
        get=lambda entity: (
            state
            if entity in {"binary_sensor.quiet_hours", "input_boolean.privacy"}
            else prior.get(entity)
        )
    )
    plans = load_routine_plans(_stage(change_set, states).records[3])
    assert tuple(axis.slot_id for axis in plans[0].optional_direct_axes) == (
        "quiet_hours",
        "privacy",
    )
    assert tuple(axis.selected_bucket for axis in plans[0].optional_direct_axes) == (True, False)
    envelope["axes"].reverse()
    assert staging_failure_tuple(lambda _: _stage(change_set, states), None)[:2] == (
        "invalid_value",
        "/canonical_descriptor_configuration/canonical_envelope/axes",
    )


@pytest.mark.spec("CA4-247/S6")
def test_both_boolean_buckets_are_rejected():
    change_set, states = _case()
    envelope = next(edit for edit in change_set["edits"] if edit["object_kind"] == "reaction")[
        "payload"
    ]["canonical_descriptor_configuration"]["canonical_envelope"]
    other = copy.deepcopy(envelope["supported_cells"][0])
    other["axis_values"][0]["value"] = True
    envelope["supported_cells"].append(other)
    assert staging_failure_tuple(lambda _: _stage(change_set, states), None)[:2] == (
        "invalid_value",
        "/canonical_descriptor_configuration/canonical_envelope/supported_cells",
    )


@pytest.mark.spec("CA4-247/S6")
@pytest.mark.parametrize(
    ("change", "path"),
    [
        ("unknown_axis", "/canonical_descriptor_configuration/canonical_envelope/axes"),
        (
            "bad_bucket",
            "/canonical_descriptor_configuration/canonical_envelope/supported_cells/0/axis_values",
        ),
        ("calibrated", "/canonical_descriptor_configuration/canonical_envelope/supported_cells/0"),
    ],
)
def test_optional_axis_envelope_is_closed(change, path):
    change_set, states = _case()
    envelope = next(edit for edit in change_set["edits"] if edit["object_kind"] == "reaction")[
        "payload"
    ]["canonical_descriptor_configuration"]["canonical_envelope"]
    if change == "unknown_axis":
        envelope["axes"][0]["slot_id"] = "other"
    elif change == "bad_bucket":
        envelope["supported_cells"][0]["axis_values"][0]["value"] = "false"
    else:
        envelope["supported_cells"][0]["calibrated"] = True
    assert staging_failure_tuple(lambda _: _stage(change_set, states), None)[:2] == (
        "invalid_value",
        path,
    )


@pytest.mark.spec("CA4-247/S6")
@pytest.mark.parametrize(
    ("change", "code", "path"),
    [
        ("axes_type", "invalid_type", "/canonical_descriptor_configuration/canonical_envelope"),
        ("cells_type", "invalid_type", "/canonical_descriptor_configuration/canonical_envelope"),
        (
            "values_type",
            "invalid_value",
            "/canonical_descriptor_configuration/canonical_envelope/supported_cells/0",
        ),
        (
            "values_length",
            "invalid_value",
            "/canonical_descriptor_configuration/canonical_envelope/supported_cells/0",
        ),
        (
            "support",
            "invalid_value",
            "/canonical_descriptor_configuration/canonical_envelope/supported_cells/0",
        ),
        (
            "calibrated",
            "invalid_value",
            "/canonical_descriptor_configuration/canonical_envelope/supported_cells/0",
        ),
        (
            "bucket_type",
            "invalid_value",
            "/canonical_descriptor_configuration/canonical_envelope/supported_cells/0/axis_values",
        ),
        (
            "bucket_fields",
            "invalid_value",
            "/canonical_descriptor_configuration/canonical_envelope/supported_cells/0/axis_values",
        ),
        (
            "bucket_kind",
            "invalid_value",
            "/canonical_descriptor_configuration/canonical_envelope/supported_cells/0/axis_values",
        ),
        (
            "bucket_value",
            "invalid_value",
            "/canonical_descriptor_configuration/canonical_envelope/supported_cells/0/axis_values",
        ),
    ],
)
def test_optional_axis_envelope_compound_conditions(change, code, path):
    change_set, states = _case()
    envelope = next(edit for edit in change_set["edits"] if edit["object_kind"] == "reaction")[
        "payload"
    ]["canonical_descriptor_configuration"]["canonical_envelope"]
    cell = envelope["supported_cells"][0]
    bucket = cell["axis_values"][0]
    if change == "axes_type":
        envelope["axes"] = "quiet_hours"
    elif change == "cells_type":
        envelope["supported_cells"] = "false"
    elif change == "values_type":
        cell["axis_values"] = "false"
    elif change == "values_length":
        cell["axis_values"] = []
    elif change == "support":
        cell["support"] = 1
    elif change == "calibrated":
        cell["calibrated"] = True
    elif change == "bucket_type":
        cell["axis_values"][0] = False
    elif change == "bucket_fields":
        bucket["extra"] = None
    elif change == "bucket_kind":
        bucket["kind"] = "integer"
    else:
        bucket["value"] = 0
    assert staging_failure_tuple(lambda _: _stage(change_set, states), None)[:2] == (code, path)


@pytest.mark.spec("CA4-247/S3")
def test_included_axis_needs_a_staged_producer():
    change_set, states = _case()
    change_set["edits"] = [
        edit for edit in change_set["edits"] if edit["object_id"] != "quiet_hours"
    ]
    assert staging_failure_tuple(lambda _: _stage(change_set, states), None)[:2] == (
        "unknown_reference",
        "/canonical_descriptor_configuration/canonical_envelope",
    )


@pytest.mark.spec("CA4-247/S17")
def test_privacy_sensor_must_be_at_a_room():
    change_set, states = _case("privacy")
    sensor = next(edit for edit in change_set["edits"] if edit["object_id"] == "privacy")
    sensor["payload"]["where"] = CASA
    assert staging_failure_tuple(lambda _: _stage(change_set, states), None)[:2] == (
        "invalid_value",
        "/where",
    )


@pytest.mark.spec("CA4-247/S17")
def test_competing_privacy_sensor_is_rejected():
    change_set, states = _case("privacy")
    original = next(edit for edit in change_set["edits"] if edit["object_id"] == "privacy")
    duplicate = copy.deepcopy(original)
    duplicate["object_id"] = "privacy_other"
    duplicate["payload"]["sensor_id"] = "privacy_other"
    duplicate["payload"]["binding"]["entity_id"] = "binary_sensor.privacy_other"
    change_set["edits"].append(duplicate)
    change_set["edits"].sort(
        key=lambda edit: (edit["owner_layer"], edit["object_kind"], edit["object_id"])
    )
    with pytest.raises(ValueError, match="Duplicate static state producer identity"):
        _stage(change_set, states)


@pytest.mark.spec("CA4-247/S17")
def test_nonboolean_privacy_sensor_is_rejected():
    change_set, states = _case("privacy")
    sensor = next(edit for edit in change_set["edits"] if edit["object_id"] == "privacy")
    replacement = numeric_sensor_edit("privacy", ROOM)
    replacement["payload"]["fact_type"] = "privacy.active"
    sensor["payload"] = replacement["payload"]
    result = staging_failure_tuple(lambda _: _stage(change_set, states), None)
    assert result[:2] == ("invalid_value", "/mapping")


@pytest.mark.spec("CA4-247/S17")
def test_privacy_fusion_is_rejected():
    change_set, states = _case("privacy")
    change_set["edits"] = [edit for edit in change_set["edits"] if edit["object_id"] != "privacy"]
    source = numeric_sensor_edit("privacy_source", ROOM)
    fusion = hysteresis_edit("privacy_fusion", "privacy_source", ROOM)
    fusion["payload"]["produces"] = "privacy.active"
    fusion["payload"]["inputs"][1]["fact_type"] = "privacy.active"
    change_set["edits"].extend((source, fusion))
    change_set["edits"].sort(
        key=lambda edit: (edit["owner_layer"], edit["object_kind"], edit["object_id"])
    )
    prior = sample_states()
    source_state = SimpleNamespace(
        state="10", attributes={"unit_of_measurement": "lx"}, last_reported=datetime.now(UTC)
    )
    states = SimpleNamespace(
        get=lambda entity: source_state if entity == "sensor.privacy_source" else prior.get(entity)
    )
    result = staging_failure_tuple(lambda _: _stage(change_set, states), None)
    assert result[:2] == ("invalid_value", "/produces")


@pytest.mark.spec("CA4-247/S11")
def test_zero_axis_routine_keeps_its_original_envelope():
    change_set = routine_change_set(power=True)
    base = _stage(change_set, sample_states())
    assert load_routine_plans(base.records[3])[0].optional_direct_axes == ()


@pytest.mark.spec("CA4-247/S12")
@pytest.mark.parametrize("axis", ["quiet_hours", "privacy"])
def test_removing_included_axis_producer_breaks_reaction(axis):
    change_set, states = _case(axis)
    base = _stage(change_set, states)
    sensor = base.registry.sensors.by_id[axis]
    edit = {
        "owner_layer": "layer2",
        "object_kind": "sensor",
        "object_id": axis,
        "operation": "remove",
        "expected_fingerprint": object_definition_fingerprint("sensor", sensor),
        "payload": None,
    }
    preview = successor_preview(base, edit, sample_states())
    assert ("living_lights", "breaking") in {
        (entry.consumer_id, entry.classification)
        for entry in preview.impact.entries
        if entry.layer == "layer5"
    }


@pytest.mark.spec("CA4-247/S12")
def test_removing_an_omitted_axis_producer_does_not_impact_reaction():
    change_set, states = _case("quiet_hours")
    reaction = next(edit for edit in change_set["edits"] if edit["object_kind"] == "reaction")
    reaction["payload"]["canonical_descriptor_configuration"]["canonical_envelope"] = {
        "axes": [],
        "supported_cells": [{"axis_values": [], "support": None, "calibrated": None}],
    }
    base = _stage(change_set, states)
    sensor = base.registry.sensors.by_id["quiet_hours"]
    edit = {
        "owner_layer": "layer2",
        "object_kind": "sensor",
        "object_id": "quiet_hours",
        "operation": "remove",
        "expected_fingerprint": object_definition_fingerprint("sensor", sensor),
        "payload": None,
    }
    preview = successor_preview(base, edit, sample_states())
    assert not any(
        entry.layer == "layer5" and entry.consumer_id == "living_lights"
        for entry in preview.impact.entries
    )


@pytest.mark.spec("CA4-247/S12")
def test_axis_sensor_binding_change_is_semantic_impact():
    change_set, states = _case("quiet_hours")
    base = _stage(change_set, states)
    sensor = base.registry.sensors.by_id["quiet_hours"]
    payload = copy.deepcopy(
        next(edit["payload"] for edit in change_set["edits"] if edit["object_id"] == "quiet_hours")
    )
    payload["binding"]["entity_id"] = "binary_sensor.quiet_hours_other"
    edit = {
        "owner_layer": "layer2",
        "object_kind": "sensor",
        "object_id": "quiet_hours",
        "operation": "replace",
        "expected_fingerprint": object_definition_fingerprint("sensor", sensor),
        "payload": payload,
    }
    prior = sample_states()
    state = SimpleNamespace(state="off", attributes={}, last_reported=datetime.now(UTC))
    changed_states = SimpleNamespace(
        get=lambda entity: (
            state if entity == "binary_sensor.quiet_hours_other" else prior.get(entity)
        )
    )
    preview = successor_preview(base, edit, changed_states)
    assert ("living_lights", "semantic_only") in {
        (entry.consumer_id, entry.classification)
        for entry in preview.impact.entries
        if entry.layer == "layer5"
    }


@pytest.mark.spec("CA4-247/S23")
@pytest.mark.spec("CA4-247/S24")
@pytest.mark.asyncio
async def test_unselected_routine_continues_when_quiet_hours_start(tmp_path):
    runtime = await start_ha_runtime(tmp_path / "optional-axis.sqlite3")
    change_set, states = _case("quiet_hours", bucket=True)
    for entity_id in ("binary_sensor.motion", "binary_sensor.casa_motion"):
        states.get(entity_id).last_reported = datetime.now(UTC)
    preview = _stage(change_set, states)
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="axis-install",
        change_set_fingerprint="axis-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    authority = await runtime.frozen_reaction_authority()
    approved = freeze_reaction_authority(
        tuple(
            (
                ReactionIdentity(reaction_id, generation_id, True),
                ReactionAuthorityState("authorized", True, True, "resident"),
            )
            for reaction_id, generation_id, _ in authority.active_modes
        ),
        authority.layer5_generation_fingerprint,
    )

    async def approved_authority():
        return approved

    runtime.frozen_reaction_authority = approved_authority
    calls = []

    class Services:
        async def async_call(
            self, domain, service, data, *, blocking, return_response, context=None
        ):
            calls.append((domain, service, data))
            states.get("light.lamp").state = "on" if service == "turn_on" else "off"

    owner = HAActiveCycle(
        SimpleNamespace(
            states=states,
            services=Services(),
            loop=asyncio.get_running_loop(),
            is_running=True,
        ),
        runtime,
        runtime.active_composition,
        control=NoBusControlIngress(),
    )

    async def cycle():
        await run_cycle(owner)
        await asyncio.sleep(0.12)
        if owner._task is not None:
            await drain(owner)

    def decisions():
        with connect(tmp_path / "optional-axis.sqlite3") as connection:
            return [
                json.loads(blob)["fact"]["value"]
                for (blob,) in connection.execute("SELECT fact_bytes FROM cycle_facts_v1")
                if json.loads(blob)["fact"]["fact_type"].startswith("reaction.decision.")
            ]

    try:
        await cycle()
        for entity_id in ("binary_sensor.motion", "binary_sensor.casa_motion"):
            states.get(entity_id).state = "on"
            states.get(entity_id).last_reported = datetime.now(UTC)
        await cycle()
        unselected = [
            decision
            for decision in decisions()
            if decision["evaluation_reason_codes"] == ["scenario_not_selected"]
        ]
        assert unselected
        activation_id = unselected[-1]["reaction_activation_id"]
        assert calls == []
        with connect(tmp_path / "optional-axis.sqlite3") as connection:
            assert not any(
                json.loads(blob)["fact"]["fact_type"] == "automation.availability"
                for (blob,) in connection.execute("SELECT fact_bytes FROM cycle_facts_v1")
            )
        states.get("binary_sensor.quiet_hours").state = "on"
        states.get("binary_sensor.quiet_hours").last_reported = datetime.now(UTC)
        await cycle()
        admitted = [decision for decision in decisions() if decision["admission"] == "admitted"]
        assert len(admitted) == 1
        assert admitted[0]["reaction_activation_id"] == activation_id
        assert calls == [("light", "turn_on", {"entity_id": "light.lamp"})]
    finally:
        await owner.aclose()
        await runtime.aclose()
