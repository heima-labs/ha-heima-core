"""CA4-50: optional quiet-hours action guard for routine bundles."""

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
from custom_components.heima.v3.contracts.fact_state import state_identity_key
from custom_components.heima.v3.contracts.fact_value_contract import FactValueContract
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.change_set_staging import decode_change_set
from custom_components.heima.v3.runtime.object_definition_fingerprint import (
    object_definition_fingerprint,
)
from custom_components.heima.v3.runtime.quiet_hours_contract import (
    validate_fixed_casa_boolean_claim_contract,
)
from custom_components.heima.v3.runtime.reaction_authority import (
    ReactionAuthorityState,
    ReactionIdentity,
    freeze_reaction_authority,
)
from custom_components.heima.v3.runtime.reaction_guard_capabilities import (
    validate_quiet_hours_binding,
)
from custom_components.heima.v3.runtime.routine_decision import (
    failed_action_guards,
    load_routine_plans,
)
from custom_components.heima.v3.runtime.staging_error import StagingFailure
from tests.v3.runtime.test_ambient_dark_guard import (
    CASA,
    LIVING,
    _dark_change_set,
    _fact,
    _hysteresis,
    _lux_states,
    _sensor,
    _stage,
    _successor_preview,
)
from tests.v3.support.active_cycle_writer import drain, run_cycle
from tests.v3.support.first_start_builders import (
    stage_first_start_change_set,
    stage_first_start_preview,
)
from tests.v3.support.no_bus_control import NoBusControlIngress


def _quiet_sensor(*, fact_type="quiet_hours.active", where=CASA, boolean=True):
    edit = copy.deepcopy(_sensor("quiet_hours", where))
    payload = edit["payload"]
    payload["binding"]["entity_id"] = "schedule.casa"
    payload["fact_type"] = fact_type
    payload["interpretation"] = (
        {
            "kind": "mapping_interpretation",
            "mapping": {"on": True, "off": False},
            "default": {"kind": "no_default"},
        }
        if boolean
        else {"kind": "numeric_interpretation"}
    )
    if boolean:
        payload["unit"] = None
        payload["unit_contract"] = None
    return edit


def _change_set(
    *, bind=True, sensor=True, fact_type="quiet_hours.active", where=CASA, boolean=True
):
    change_set = _dark_change_set(False)
    if sensor:
        change_set["edits"].append(_quiet_sensor(fact_type=fact_type, where=where, boolean=boolean))
    if bind:
        profile = next(e for e in change_set["edits"] if e["object_kind"] == "guard_profile")
        profile["payload"]["bindings"].append(
            {
                "capability": {"capability_id": "quiet_hours.v1", "version": "1"},
                "canonical_binding": {"fact_type": fact_type, "where": where},
            }
        )
    change_set["edits"].sort(key=lambda e: (e["owner_layer"], e["object_kind"], e["object_id"]))
    return change_set


@pytest.mark.spec("CA4-50/S1")
@pytest.mark.spec("CA4-50/S2")
@pytest.mark.spec("CA4-50/S3")
@pytest.mark.parametrize(
    ("value", "available", "failed"),
    [
        (True, True, ("quiet_hours.v1",)),
        (False, True, ()),
        (False, False, ("quiet_hours.v1",)),
        ("MISSING", False, ("quiet_hours.v1",)),
        (None, False, ("quiet_hours.v1",)),
        ("off", True, ("quiet_hours.v1",)),
        (0, True, ("quiet_hours.v1",)),
    ],
)
def test_quiet_hours_only_available_exact_false_passes(value, available, failed):
    plan = load_routine_plans(_stage(_change_set()).records[3])[0]
    key = state_identity_key("quiet_hours.active", Location("casa"))
    assert key.where == Location("casa")
    fact = None if value == "MISSING" else _fact(value, available=available)
    assert (
        failed_action_guards(
            plan, SimpleNamespace(current_layer2_facts={key: fact}, semantic_claims={})
        )
        == failed
    )


@pytest.mark.spec("CA4-50/S4")
def test_unbound_quiet_hours_does_not_veto():
    plan = load_routine_plans(_stage(_change_set(bind=False)).records[3])[0]
    assert (
        failed_action_guards(
            plan,
            SimpleNamespace(
                current_layer2_facts={
                    state_identity_key("quiet_hours.active", Location("casa")): _fact(True)
                }
            ),
        )
        == ()
    )


def test_boolean_fusion_can_produce_quiet_hours_claim():
    change_set = _change_set(sensor=False)
    rule = _hysteresis("quiet_fusion", "outdoor_lux", CASA)
    rule["payload"]["produces"] = "quiet_hours.active"
    rule["payload"]["inputs"][1]["fact_type"] = "quiet_hours.active"
    change_set["edits"].extend((_sensor("outdoor_lux", CASA), rule))
    change_set["edits"].sort(key=lambda e: (e["owner_layer"], e["object_kind"], e["object_id"]))
    plan = load_routine_plans(_stage(change_set).records[3])[0]
    assert plan.action_guards[0].capability_id == "quiet_hours.v1"


def test_ambient_and_quiet_action_guards_share_ordered_evaluation():
    change_set = _dark_change_set()
    change_set["edits"].append(_quiet_sensor())
    profile = next(item for item in change_set["edits"] if item["object_kind"] == "guard_profile")
    profile["payload"]["bindings"].append(
        {
            "capability": {"capability_id": "quiet_hours.v1", "version": "1"},
            "canonical_binding": {"fact_type": "quiet_hours.active", "where": CASA},
        }
    )
    change_set["edits"].sort(key=lambda e: (e["owner_layer"], e["object_kind"], e["object_id"]))
    plan = load_routine_plans(_stage(change_set).records[3])[0]
    assert tuple(item.capability_id for item in plan.action_guards) == (
        "ambient_dark",
        "quiet_hours.v1",
    )
    facts = {
        state_identity_key("room_signal.dark_living_dark", Location("casa")): _fact(False),
        state_identity_key("quiet_hours.active", Location("casa")): _fact(True),
    }
    assert failed_action_guards(
        plan, SimpleNamespace(current_layer2_facts=facts, semantic_claims={})
    ) == (
        "ambient_dark",
        "quiet_hours.v1",
    )


@pytest.mark.parametrize(
    "bind",
    [
        pytest.param(True, marks=(pytest.mark.spec("CA4-50/S5"), pytest.mark.spec("CA4-202/S4"))),
        pytest.param(False, marks=pytest.mark.spec("CA4-50/S4")),
    ],
)
@pytest.mark.asyncio
async def test_schedule_change_releases_open_guard_veto(tmp_path, bind):
    runtime = await start_ha_runtime(tmp_path / "quiet.sqlite3")
    base = _lux_states(living_lux=5)
    schedule = SimpleNamespace(state="on", attributes={}, last_reported=datetime.now(UTC))
    states = SimpleNamespace(
        get=lambda entity: schedule if entity == "schedule.casa" else base.get(entity)
    )
    for entity_id in ("binary_sensor.motion", "binary_sensor.casa_motion"):
        states.get(entity_id).last_reported = datetime.now(UTC)
    change_set = _change_set(bind=bind)
    registry = stage_first_start_change_set(change_set, area_names={}, states=states)
    preview = stage_first_start_preview(
        registry, layer5_edits=decode_change_set(change_set).layer5_edits
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="quiet-install",
        change_set_fingerprint="quiet-edit",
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
            states=states, services=Services(), loop=asyncio.get_running_loop(), is_running=True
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
        with connect(tmp_path / "quiet.sqlite3") as connection:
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
        if not bind:
            admitted = [item for item in decisions() if item["admission"] == "admitted"]
            assert len(admitted) == 1
            assert calls == [("light", "turn_on", {"entity_id": "light.lamp"})]
            return
        blocked = [item for item in decisions() if item["admission"] == "blocked"]
        assert blocked, decisions()
        assert blocked[-1]["admission_suppression_codes"] == ["action_guard_active"]
        activation_id = blocked[-1]["reaction_activation_id"]
        assert activation_id and calls == []
        schedule.state = "off"
        schedule.last_reported = datetime.now(UTC)
        await cycle()
        admitted = [item for item in decisions() if item["admission"] == "admitted"]
        assert len(admitted) == 1
        assert admitted[0]["reaction_activation_id"] == activation_id
        assert calls == [("light", "turn_on", {"entity_id": "light.lamp"})]
    finally:
        await owner.aclose()
        await runtime.aclose()


@pytest.mark.parametrize(
    ("fact_type", "where", "sensor", "boolean", "expected"),
    [
        (
            "other.boolean",
            CASA,
            True,
            True,
            (
                "invalid_value",
                "/bindings/1/canonical_binding/fact_type",
                {},
                "layer5",
                "guard_profile",
                "living_occupancy",
            ),
        ),
        (
            "quiet_hours.active",
            LIVING,
            True,
            True,
            (
                "invalid_value",
                "/bindings/1/canonical_binding/where",
                {},
                "layer5",
                "guard_profile",
                "living_occupancy",
            ),
        ),
        (
            "quiet_hours.active",
            CASA,
            False,
            True,
            (
                "unknown_reference",
                "/bindings/1/canonical_binding/fact_type",
                {"reference_kind": "state_producer"},
                "layer5",
                "guard_profile",
                "living_occupancy",
            ),
        ),
        (
            "quiet_hours.active",
            CASA,
            True,
            False,
            ("invalid_value", "/mapping", {}, "layer2", "sensor", "quiet_hours"),
        ),
    ],
)
def test_binding_rejects_noncanonical_or_unbound_producer(
    fact_type, where, sensor, boolean, expected
):
    with pytest.raises(StagingFailure) as caught:
        _stage(_change_set(fact_type=fact_type, where=where, sensor=sensor, boolean=boolean))
    failure = caught.value
    assert (
        failure.code,
        failure.field_path,
        failure.params,
        failure.owner_layer,
        failure.object_kind,
        failure.object_id,
    ) == expected


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        ("extra", ("invalid_value", "/bindings/1/previous_cycle", {})),
        ("version", ("invalid_value", "/bindings/1/capability/version", {})),
    ],
)
def test_quiet_binding_shape_and_version_fail_with_edit_identity(change, expected):
    change_set = _change_set()
    profile = next(item for item in change_set["edits"] if item["object_kind"] == "guard_profile")
    binding = profile["payload"]["bindings"][1]
    if change == "extra":
        binding["previous_cycle"] = False
    else:
        binding["capability"]["version"] = "2"
    with pytest.raises(StagingFailure) as caught:
        _stage(change_set)
    failure = caught.value
    assert (failure.code, failure.field_path, failure.params) == expected
    assert (failure.owner_layer, failure.object_kind, failure.object_id) == (
        "layer5",
        "guard_profile",
        "living_occupancy",
    )


def test_quiet_binding_rejects_nonboolean_staged_producer():
    claim = ("quiet_hours.active", Location("casa"))
    fake = SimpleNamespace(
        fusions=SimpleNamespace(value_contracts={}),
        sensors=SimpleNamespace(
            value_contracts={claim: FactValueContract("numeric", canonical_unit="lx")}
        ),
    )
    binding = {
        "capability_id": "quiet_hours.v1",
        "version": "1",
        "fact_type": "quiet_hours.active",
        "where": {"scope": "casa", "room_id": None},
    }
    with pytest.raises(StagingFailure) as caught:
        validate_quiet_hours_binding(binding, "/bindings/1", fake)
    failure = caught.value.bind("layer5", "guard_profile", "living_occupancy")
    assert (
        failure.code,
        failure.field_path,
        failure.params,
        failure.owner_layer,
        failure.object_kind,
        failure.object_id,
    ) == (
        "invalid_value",
        "/bindings/1/fact_type",
        {},
        "layer5",
        "guard_profile",
        "living_occupancy",
    )


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        ("extra", ("invalid_value", "/bindings/1")),
        ("version", ("invalid_value", "/bindings/1/version")),
        ("where", ("invalid_value", "/bindings/1/where")),
    ],
)
def test_quiet_validator_reports_exact_binding_fields(change, expected):
    candidate = _stage(_change_set()).registry
    binding = {
        "capability_id": "quiet_hours.v1",
        "version": "1",
        "fact_type": "quiet_hours.active",
        "where": {"scope": "casa", "room_id": None},
    }
    if change == "extra":
        binding["previous_cycle"] = False
    elif change == "version":
        binding["version"] = "2"
    else:
        binding["where"] = {"scope": "room", "room_id": "living", "extra": True}
    with pytest.raises(StagingFailure) as caught:
        validate_quiet_hours_binding(binding, "/bindings/1", candidate)
    failure = caught.value.bind("layer5", "guard_profile", "living_occupancy")
    assert (failure.code, failure.field_path) == expected
    assert failure.params == {}
    assert (failure.owner_layer, failure.object_kind, failure.object_id) == (
        "layer5",
        "guard_profile",
        "living_occupancy",
    )


@pytest.mark.parametrize(
    ("fact_type", "contract", "reject"),
    [
        ("quiet_hours.active", FactValueContract("numeric", canonical_unit="lx"), True),
        ("other.value", FactValueContract("numeric", canonical_unit="lx"), False),
        ("quiet_hours.active", FactValueContract("boolean"), False),
    ],
)
def test_quiet_output_contract_decision(fact_type, contract, reject):
    if reject:
        with pytest.raises(StagingFailure) as caught:
            validate_fixed_casa_boolean_claim_contract(
                fact_type, contract, "/mapping", Location("casa")
            )
        assert (caught.value.code, caught.value.field_path, caught.value.params) == (
            "invalid_value",
            "/mapping",
            {},
        )
    else:
        validate_fixed_casa_boolean_claim_contract(
            fact_type, contract, "/mapping", Location("casa")
        )


def _sensor_replace(base, change_set, *, entity_id=None, remove=False):
    sensor = base.registry.sensors.by_id["quiet_hours"]
    edit = {
        "owner_layer": "layer2",
        "object_kind": "sensor",
        "object_id": "quiet_hours",
        "operation": "remove" if remove else "replace",
        "expected_fingerprint": object_definition_fingerprint("sensor", sensor),
        "payload": None,
    }
    if not remove:
        payload = copy.deepcopy(
            next(
                item["payload"]
                for item in change_set["edits"]
                if item["object_id"] == "quiet_hours"
            )
        )
        payload["binding"]["entity_id"] = entity_id
        edit["payload"] = payload
    return edit


@pytest.mark.spec("CA4-50/S5")
def test_quiet_sensor_change_is_semantic_and_removal_breaks():
    change_set = _change_set()
    base = _stage(change_set)
    changed = _successor_preview(
        base, _sensor_replace(base, change_set, entity_id="input_boolean.quiet")
    )
    removed = _successor_preview(base, _sensor_replace(base, change_set, remove=True))
    assert ("guard_profile:living_occupancy", "semantic_only", "quiet_hours.v1 guard") in {
        (entry.consumer_id, entry.classification, entry.cause)
        for entry in changed.impact.entries
        if entry.layer == "layer5"
    }
    assert ("guard_profile:living_occupancy", "breaking", "quiet_hours.v1 guard") in {
        (entry.consumer_id, entry.classification, entry.cause)
        for entry in removed.impact.entries
        if entry.layer == "layer5"
    }
