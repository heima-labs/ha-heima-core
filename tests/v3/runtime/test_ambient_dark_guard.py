"""CA4-192: the optional `ambient_dark` guard on routine bundles (Layer 5 §3.2)."""

import asyncio
import copy
import json
from dataclasses import replace
from datetime import UTC, datetime
from sqlite3 import connect
from types import SimpleNamespace

import pytest

pytestmark = pytest.mark.usefixtures("fast_room_exit")


from custom_components.heima.v3.adapters.ha.active_cycle import HAActiveCycle
from custom_components.heima.v3.adapters.ha.reaction_resources import (
    reaction_descriptor_labels,
)
from custom_components.heima.v3.adapters.ha.startup import start_ha_runtime
from custom_components.heima.v3.contracts.fact_state import state_identity_key
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.change_set_staging import decode_change_set
from custom_components.heima.v3.runtime.fusion_staging import (
    DirectStrategy,
    FactRef,
    FormulaStrategy,
    FusionRule,
)
from custom_components.heima.v3.runtime.light_state_translation import (
    compiled_light_variant,
)
from custom_components.heima.v3.runtime.reaction_authority import (
    ReactionAuthorityState,
    ReactionIdentity,
    freeze_reaction_authority,
)
from custom_components.heima.v3.runtime.reaction_guard_capabilities import (
    ambient_dark_producer_failure,
    routine_required_capabilities,
    validate_ambient_dark_binding,
)
from custom_components.heima.v3.runtime.routine_decision import (
    failed_action_guards,
    load_routine_plans,
)
from custom_components.heima.v3.runtime.staging_error import StagingFailure
from tests.v3.support import registry_solar_candidate as solar
from tests.v3.support.active_cycle_writer import drain, run_cycle
from tests.v3.support.first_start_builders import (
    make_edit,
    routine_change_set,
    sample_states,
)
from tests.v3.support.no_bus_control import NoBusControlIngress
from tests.v3.support.occupancy_builders import (
    hysteresis_edit as _hysteresis,
)
from tests.v3.support.occupancy_builders import (
    numeric_sensor_edit as _sensor,
)

LIVING = {"scope": "room", "room_id": "living", "zone_id": None, "room_ids": None}
CASA = {"scope": "casa", "room_id": None, "zone_id": None, "room_ids": None}
KITCHEN = {"scope": "room", "room_id": "kitchen", "zone_id": None, "room_ids": None}


def _dark_binding(fusion_id, where):
    return {
        "capability_id": "ambient_dark",
        "version": "1",
        "fact_type": f"room_signal.dark_{fusion_id}",
        "where": where,
    }


def _dark_change_set(binding=None, *, extra=(), power=True, maximum=None):
    """Routine on `living` plus a living lux Sensor and its `below` hysteresis."""
    change_set = routine_change_set(power=power, maximum=maximum)
    change_set["edits"].extend(
        (
            _sensor("living_lux", LIVING),
            _hysteresis("living_dark", "living_lux", LIVING),
            *extra,
        )
    )
    profile = next(e for e in change_set["edits"] if e["object_kind"] == "guard_profile")
    if binding is not False:
        selected = binding or _dark_binding("living_dark", LIVING)
        profile["payload"]["bindings"].insert(
            0,
            {
                "capability": {key: selected[key] for key in ("capability_id", "version")},
                "canonical_binding": {key: selected[key] for key in ("fact_type", "where")},
            },
        )
    change_set["edits"].sort(key=lambda e: (e["owner_layer"], e["object_kind"], e["object_id"]))
    return change_set


def _kitchen_edits():
    room = make_edit(
        "room",
        "kitchen",
        {
            "room_id": "kitchen",
            "ha_area_id": None,
            "display_name": "Kitchen",
            "floor": 0,
            "enclosure": "interior",
        },
    )
    return (
        room,
        _sensor("kitchen_lux", KITCHEN),
        _hysteresis("kitchen_dark", "kitchen_lux", KITCHEN),
    )


def _lux_states(**lux):
    states = sample_states()
    items = {
        entity: states.get(entity)
        for entity in (
            "light.lamp",
            "binary_sensor.motion",
            "binary_sensor.casa_motion",
        )
    }
    for sensor_id, value in lux.items():
        items[f"sensor.{sensor_id}"] = SimpleNamespace(
            state=str(value),
            attributes={"unit_of_measurement": "lx"},
            last_reported=datetime.now(UTC),
        )
    for entity_id in ("living_lux", "outdoor_lux", "kitchen_lux"):
        items.setdefault(
            f"sensor.{entity_id}",
            SimpleNamespace(state="5", attributes={"unit_of_measurement": "lx"}),
        )
    return SimpleNamespace(get=items.get)


def _stage(change_set):
    from tests.v3.support.first_start_builders import (
        stage_first_start_change_set,
        stage_first_start_preview,
    )

    decoded = decode_change_set(change_set)
    registry = stage_first_start_change_set(change_set, area_names={}, states=_lux_states())
    return stage_first_start_preview(registry, layer5_edits=decoded.layer5_edits)


def _staging_failure(change_set):
    with pytest.raises(StagingFailure) as caught:
        _stage(change_set)
    return caught.value.code, caught.value.field_path, caught.value.params


def _fact(value, *, available=True):
    return SimpleNamespace(value=value, how=SimpleNamespace(available=available))


@pytest.mark.spec("CA4-192/S1")
@pytest.mark.spec("CA4-192/S2")
@pytest.mark.spec("CA4-192/S4")
@pytest.mark.asyncio
async def test_dark_room_entry_admits_daylight_blocks_and_own_light_does_not_revoke(
    tmp_path,
):
    """End to end through HA ports: dark entry acts, lit entry blocks, lights do not revoke."""
    runtime = await start_ha_runtime(tmp_path / "dark.sqlite3")
    states = _lux_states(living_lux=5)
    for entity_id in ("binary_sensor.motion", "binary_sensor.casa_motion"):
        states.get(entity_id).last_reported = datetime.now(UTC)
    change_set = _dark_change_set()
    from tests.v3.support.first_start_builders import (
        stage_first_start_change_set,
        stage_first_start_preview,
    )

    registry = stage_first_start_change_set(change_set, area_names={}, states=states)
    preview = stage_first_start_preview(
        registry, layer5_edits=decode_change_set(change_set).layer5_edits
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="dark-install",
        change_set_fingerprint="dark-edit",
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

    def motion(state):
        for entity_id in ("binary_sensor.motion", "binary_sensor.casa_motion"):
            states.get(entity_id).state = state
            states.get(entity_id).last_reported = datetime.now(UTC)

    def lux(value):
        states.get("sensor.living_lux").state = str(value)
        states.get("sensor.living_lux").last_reported = datetime.now(UTC)

    def decisions():
        with connect(tmp_path / "dark.sqlite3") as connection:
            return [
                json.loads(blob)["fact"]["value"]
                for (blob,) in connection.execute("SELECT fact_bytes FROM cycle_facts_v1")
                if json.loads(blob)["fact"]["fact_type"].startswith("reaction.decision.")
            ]

    try:
        await cycle()
        motion("on")
        await cycle()
        # S1: present while dark (5 lx <= 20) -> admitted.
        assert calls == [("light", "turn_on", {"entity_id": "light.lamp"})]
        # S4: the lamp raises lux above the exit threshold; the admitted action stays.
        lux(300)
        await cycle()
        assert calls == [("light", "turn_on", {"entity_id": "light.lamp"})]
        assert states.get("light.lamp").state == "on"
        # S2: leave, switch off by hand, re-enter in daylight -> blocked, no ApplyStep.
        motion("off")
        states.get("light.lamp").state = "off"
        await cycle()
        await asyncio.sleep(0.05)
        motion("on")
        await cycle()
        assert calls == [("light", "turn_on", {"entity_id": "light.lamp"})]
        blocked = [d for d in decisions() if d["admission"] == "blocked"]
        # The manual switch-off also opened a hold; the guard veto is recorded beside it.
        assert "action_guard_active" in blocked[-1]["admission_suppression_codes"]
        assert blocked[-1]["failed_guard_capabilities"] == ["ambient_dark"]
        assert blocked[-1]["outcome"] == "eligible"
    finally:
        await owner.aclose()
        await runtime.aclose()


@pytest.mark.parametrize(
    "interruption",
    [
        pytest.param(
            None,
            marks=(
                pytest.mark.spec("CA4-202/S1"),
                pytest.mark.spec("CA4-202/S2"),
                pytest.mark.spec("CA4-202/S3"),
                pytest.mark.spec("CA4-202/S6"),
                pytest.mark.spec("CA4-202/S7"),
            ),
        ),
        pytest.param("vacancy", marks=pytest.mark.spec("CA4-202/S4")),
        pytest.param(
            "manual",
            marks=(pytest.mark.spec("CA4-202/S5"), pytest.mark.spec("CA4-202/S16")),
        ),
    ],
)
@pytest.mark.asyncio
async def test_daylight_entry_continues_once_at_dusk_with_same_activation(tmp_path, interruption):
    runtime = await start_ha_runtime(tmp_path / "continuation.sqlite3")
    states = _lux_states(living_lux=300)
    for entity_id in ("binary_sensor.motion", "binary_sensor.casa_motion"):
        states.get(entity_id).last_reported = datetime.now(UTC)
    change_set = _dark_change_set()
    from tests.v3.support.first_start_builders import (
        stage_first_start_change_set,
        stage_first_start_preview,
    )

    registry = stage_first_start_change_set(change_set, area_names={}, states=states)
    preview = stage_first_start_preview(
        registry, layer5_edits=decode_change_set(change_set).layer5_edits
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="continuation-install",
        change_set_fingerprint="continuation-edit",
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
        with connect(tmp_path / "continuation.sqlite3") as connection:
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
        blocked = [d for d in decisions() if d["admission"] == "blocked"]
        assert blocked[-1]["admission_suppression_codes"] == ["action_guard_active"]
        activation_id = blocked[-1]["reaction_activation_id"]
        assert activation_id
        assert calls == []
        await cycle()
        assert calls == []
        if interruption == "vacancy":
            for entity_id in ("binary_sensor.motion", "binary_sensor.casa_motion"):
                states.get(entity_id).state = "off"
                states.get(entity_id).last_reported = datetime.now(UTC)
            await cycle()
        elif interruption == "manual":
            states.get("light.lamp").state = "on"
            await cycle()
            states.get("light.lamp").state = "off"
            await cycle()
        states.get("sensor.living_lux").state = "5"
        states.get("sensor.living_lux").last_reported = datetime.now(UTC)
        await cycle()
        admitted = [d for d in decisions() if d["admission"] == "admitted"]
        if interruption is not None:
            assert admitted == []
            assert calls == []
            return
        assert len(admitted) == 1
        assert admitted[0]["reaction_activation_id"] == activation_id
        assert calls == [("light", "turn_on", {"entity_id": "light.lamp"})]
        states.get("sensor.living_lux").state = "300"
        states.get("sensor.living_lux").last_reported = datetime.now(UTC)
        await cycle()
        states.get("sensor.living_lux").state = "5"
        states.get("sensor.living_lux").last_reported = datetime.now(UTC)
        await cycle()
        assert len(calls) == 1
    finally:
        await owner.aclose()
        await runtime.aclose()


@pytest.mark.spec("CA4-192/S1")
@pytest.mark.spec("CA4-192/S2")
@pytest.mark.spec("CA4-192/S3")
@pytest.mark.parametrize(
    ("fact", "failed"),
    [
        (_fact(True), ()),
        (_fact(False), ("ambient_dark",)),
        (_fact(None, available=False), ("ambient_dark",)),
        (None, ("ambient_dark",)),
        (_fact("dark"), ("ambient_dark",)),
        (_fact(1), ("ambient_dark",)),
    ],
)
def test_ambient_dark_evaluator_passes_only_available_true(fact, failed):
    """S3: an unavailable or stale lux input makes the output unavailable; it vetoes."""
    plan = load_routine_plans(_stage(_dark_change_set()).records[3])[0]
    assert len(plan.action_guards) == 1
    facts = (
        {}
        if fact is None
        else {
            state_identity_key(
                "room_signal.dark_living_dark", Location("room", room_id="living")
            ): fact
        }
    )
    snapshot = SimpleNamespace(current_layer2_facts=facts, semantic_claims={})
    assert failed_action_guards(plan, snapshot) == failed


@pytest.mark.spec("CA4-192/S5")
def test_casa_outdoor_lux_binding_stages():
    edits = (
        _sensor("outdoor_lux", CASA),
        _hysteresis("outdoor_dark", "outdoor_lux", CASA),
    )
    preview = _stage(_dark_change_set(_dark_binding("outdoor_dark", CASA), extra=edits))
    plan = load_routine_plans(preview.records[3])[0]
    dark_key = state_identity_key("room_signal.dark_outdoor_dark", Location("casa"))
    assert plan.action_guards[0].inputs[0].key == dark_key
    snapshot = SimpleNamespace(current_layer2_facts={dark_key: _fact(False)}, semantic_claims={})
    assert failed_action_guards(plan, snapshot) == ("ambient_dark",)


def _solar_candidate(*, direction="below", source="external.solar_elevation"):
    definitions = solar.build_definitions()
    rule = FusionRule(
        "sun_dark",
        (
            FactRef(source, Location("casa")),
            FactRef("external.sun_dark", Location("casa"), previous_cycle=True),
        ),
        FormulaStrategy(
            "numeric.hysteresis_condition.v1",
            {
                "source_unit": "rad",
                "direction": direction,
                "entry_threshold": -0.1 if direction == "below" else 0.1,
                "exit_threshold": 0.1 if direction == "below" else -0.1,
            },
        ),
        "external.sun_dark",
        Location("casa"),
    )
    return solar.stage(replace(definitions, fusions=(*definitions.fusions, rule)))


SUN_BINDING = {
    "capability_id": "ambient_dark",
    "version": "1",
    "fact_type": "external.sun_dark",
    "where": {
        "scope": "casa",
        "room_id": None,
    },  # archive form (direct binding validation)
}


@pytest.mark.spec("CA4-192/S6")
def test_solar_elevation_hysteresis_binding_stages():
    candidate = _solar_candidate()
    validate_ambient_dark_binding(
        SUN_BINDING, "/bindings/0", Location("room", room_id="living"), candidate
    )


@pytest.mark.spec("CA4-192/S8")
@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"direction": "above"}, "direction below"),
        ({"source": "external.solar_azimuth"}, "solar elevation"),
    ],
)
def test_solar_binding_rejects_above_and_azimuth(kwargs, message):
    candidate = _solar_candidate(**kwargs)
    with pytest.raises(StagingFailure, match=message) as caught:
        validate_ambient_dark_binding(
            SUN_BINDING, "/bindings/0", Location("room", room_id="living"), candidate
        )
    assert (caught.value.code, caught.value.field_path) == (
        "invalid_value",
        "/bindings/0/fact_type",
    )


@pytest.mark.spec("CA4-259/S20")
@pytest.mark.parametrize(
    ("strategy", "source", "unit", "sensor_staged", "failure"),
    [
        ("hysteresis", "external.solar_elevation", "rad", True, None),
        ("direct", "external.solar_elevation", "rad", True, "strategy"),
        ("other_formula", "external.solar_elevation", "rad", True, "strategy"),
        ("hysteresis", "external.solar_elevation", "lx", True, None),
        ("hysteresis", "external.solar_elevation", "lx", False, "source"),
        ("hysteresis", "external.solar_elevation", "deg", True, "source"),
        ("hysteresis", "external.solar_azimuth", "rad", True, "source"),
        ("hysteresis", "external.solar_azimuth", "lx", True, None),
    ],
)
def test_ambient_dark_producer_requirements(strategy, source, unit, sensor_staged, failure):
    candidate = _solar_candidate()
    rule = candidate.fusions.rules[-1]
    sensor = next(
        item for item in candidate.sensors.sensors if item.fact_type == "external.solar_elevation"
    )
    if source != "external.solar_elevation":
        rule = replace(rule, inputs=(replace(rule.inputs[0], fact_type=source), *rule.inputs[1:]))
        sensor = replace(sensor, fact_type=source)
    if strategy == "direct":
        rule = replace(rule, strategy=DirectStrategy())
    elif strategy == "other_formula":
        rule = replace(rule, strategy=FormulaStrategy("other.formula", {}))
    else:
        rule = replace(
            rule,
            strategy=replace(
                rule.strategy,
                configuration={**rule.strategy.configuration, "source_unit": unit},
            ),
        )
    sensors = (sensor,) if sensor_staged else ()
    assert ambient_dark_producer_failure(rule, sensors) == failure


@pytest.mark.spec("CA4-192/S7")
def test_other_room_dark_output_is_rejected():
    change_set = _dark_change_set(_dark_binding("kitchen_dark", KITCHEN), extra=_kitchen_edits())
    assert _staging_failure(change_set) == (
        "invalid_value",
        "/bindings/0/canonical_binding/where",
        {},
    )


@pytest.mark.spec("CA4-192/S8")
def test_above_hysteresis_is_rejected():
    change_set = _dark_change_set(
        _dark_binding("living_bright", LIVING),
        extra=(_hysteresis("living_bright", "living_lux", LIVING, direction="above"),),
    )
    assert _staging_failure(change_set) == (
        "invalid_value",
        "/bindings/0/canonical_binding/fact_type",
        {},
    )


@pytest.mark.spec("CA4-192/S8")
def test_non_lx_input_is_rejected():
    change_set = _dark_change_set(
        _dark_binding("living_angle_dark", LIVING),
        extra=(
            _sensor("living_angle", LIVING, unit="deg"),
            _hysteresis("living_angle_dark", "living_angle", LIVING, unit="deg"),
        ),
    )
    states = _lux_states()
    items = {
        e: states.get(e)
        for e in ("light.lamp", "binary_sensor.motion", "binary_sensor.casa_motion")
    }
    items["sensor.living_lux"] = states.get("sensor.living_lux")
    items["sensor.living_angle"] = SimpleNamespace(
        state="5", attributes={"unit_of_measurement": "deg"}
    )
    from tests.v3.support.first_start_builders import (
        stage_first_start_change_set,
        stage_first_start_preview,
    )

    registry = stage_first_start_change_set(
        change_set, area_names={}, states=SimpleNamespace(get=items.get)
    )
    with pytest.raises(StagingFailure) as caught:
        stage_first_start_preview(registry, layer5_edits=decode_change_set(change_set).layer5_edits)
    assert (caught.value.code, caught.value.field_path) == (
        "invalid_value",
        "/bindings/0/canonical_binding/fact_type",
    )


@pytest.mark.spec("CA4-192/S8")
def test_other_strategy_and_raw_boolean_are_rejected():
    physical = _dark_change_set(
        {
            "capability_id": "ambient_dark",
            "version": "1",
            "fact_type": "occupancy.physical",
            "where": LIVING,
        }
    )
    assert _staging_failure(physical) == (
        "invalid_value",
        "/bindings/0/canonical_binding/fact_type",
        {},
    )
    raw = _dark_change_set(
        {
            "capability_id": "ambient_dark",
            "version": "1",
            "fact_type": "occupancy.evidence.motion.motion",
            "where": LIVING,
        }
    )
    assert _staging_failure(raw) == (
        "unknown_reference",
        "/bindings/0/canonical_binding/fact_type",
        {"reference_kind": "fusion_rule"},
    )


@pytest.mark.spec("CA4-192/S9")
def test_routine_without_binding_is_unaffected_in_daylight():
    preview = _stage(_dark_change_set(False))
    plan = load_routine_plans(preview.records[3])[0]
    assert plan.action_guards == ()
    assert (
        failed_action_guards(plan, SimpleNamespace(current_layer2_facts={}, semantic_claims={}))
        == ()
    )


@pytest.mark.spec("CA4-192/S12")
def test_non_room_subject_is_rejected():
    change_set = _dark_change_set()
    profile = next(e for e in change_set["edits"] if e["object_kind"] == "guard_profile")
    profile["payload"]["subject"] = CASA
    code, path, _ = _staging_failure(change_set)
    assert (code, path) == ("invalid_value", "/subject/scope")
    preview = _stage(_dark_change_set())
    with pytest.raises(StagingFailure, match="Room subject"):
        validate_ambient_dark_binding(
            _dark_binding("living_dark", {"scope": "room", "room_id": "living"}),
            "/bindings/0",
            Location("casa"),
            preview.registry,
        )


@pytest.mark.spec("CA4-192/S11")
def test_required_set_stays_occupancy_and_binding_is_admin_added():
    """A learner candidate carries only the required set; the admin adds the optional one."""
    assert routine_required_capabilities(("default",)) == ("occupancy",)
    without = _stage(_dark_change_set(False))
    with_dark = _stage(_dark_change_set())
    old = json.loads(without.records[3].definition_bytes)["definitions"][0]
    new = json.loads(with_dark.records[3].definition_bytes)["definitions"][0]
    assert (
        old["guard_profile_definition_fingerprint"] != new["guard_profile_definition_fingerprint"]
    )


@pytest.mark.spec("CA4-195/S8")
def test_required_capability_union_follows_member_variants():
    assert routine_required_capabilities(("default",)) == ("occupancy",)
    assert routine_required_capabilities(("safe_direction", "safe_direction")) == ()
    assert routine_required_capabilities(("safe_direction", "default")) == ("occupancy",)


@pytest.mark.spec("CA4-195/S11")
def test_unaccepted_compiled_target_derives_default_variant():
    preview = _stage(_dark_change_set(power=False, maximum=120))
    compiled = json.loads(preview.records[3].definition_bytes)["definitions"][0]["compiled_bundle"][
        0
    ]
    assert compiled_light_variant(compiled) == "safe_direction"
    changed = {**compiled, "targeted_facets": ["power", "brightness"]}
    assert compiled_light_variant(changed) == "default"


@pytest.mark.spec("CA4-195/S1")
@pytest.mark.spec("CA4-195/S5")
def test_power_off_profile_may_omit_or_keep_occupancy_binding():
    change_set = _dark_change_set(power=False, maximum=120)
    profile = next(item for item in change_set["edits"] if item["object_kind"] == "guard_profile")
    profile["payload"]["bindings"] = []
    preview = _stage(change_set)
    plan = load_routine_plans(preview.records[3])[0]
    assert plan.guard_key is None
    assert plan.members[0].semantic_variant_id == "safe_direction"
    with_binding = _stage(_dark_change_set(power=False, maximum=120))
    assert load_routine_plans(with_binding.records[3])[0].guard_key is not None


@pytest.mark.spec("CA4-195/S6")
@pytest.mark.spec("CA4-195/S7")
@pytest.mark.parametrize("mixed", [False, True])
def test_power_on_member_requires_bound_occupancy(mixed):
    change_set = _dark_change_set(power=True)
    reaction = next(item for item in change_set["edits"] if item["object_kind"] == "reaction")
    if mixed:
        off = copy.deepcopy(reaction["payload"]["canonical_descriptor_configuration"]["bundle"][0])
        off["parameters"]["power"] = False
        reaction["payload"]["canonical_descriptor_configuration"]["bundle"].append(off)
    profile = next(item for item in change_set["edits"] if item["object_kind"] == "guard_profile")
    profile["payload"]["bindings"] = []
    code, path, _ = _staging_failure(change_set)
    assert (code, path) == (
        "invalid_value",
        "/canonical_descriptor_configuration/guard_profile_id",
    )


@pytest.mark.parametrize(
    ("bindings", "expected"),
    [
        (
            "missing_occupancy",
            (
                "invalid_value",
                "/canonical_descriptor_configuration/guard_profile_id",
                {},
            ),
        ),
        ("duplicate", ("duplicate", "/bindings", {})),
        ("unordered", ("duplicate", "/bindings", {})),
        ("unknown", ("invalid_value", "/bindings/0/capability/capability_id", {})),
        ("extra_field", ("invalid_value", "/bindings/0/previous_cycle", {})),
        ("version", ("invalid_value", "/bindings/0/capability/version", {})),
    ],
)
def test_guard_binding_list_is_canonical_and_closed(bindings, expected):
    change_set = _dark_change_set()
    profile = next(e for e in change_set["edits"] if e["object_kind"] == "guard_profile")
    items = profile["payload"]["bindings"]
    dark = copy.deepcopy(items[0])
    if bindings == "missing_occupancy":
        del items[1]
    elif bindings == "duplicate":
        items.insert(0, dark)
    elif bindings == "unordered":
        items.reverse()
    elif bindings == "unknown":
        items[0] = {
            **dark,
            "capability": {**dark["capability"], "capability_id": "privacy"},
        }
    elif bindings == "extra_field":
        items[0] = {**dark, "previous_cycle": False}
    else:
        items[0] = {**dark, "capability": {**dark["capability"], "version": "2"}}
    assert _staging_failure(change_set) == expected


@pytest.mark.spec("CA4-195/S5")
@pytest.mark.asyncio
async def test_lux_sensor_and_dark_guard_survive_restart(tmp_path, monkeypatch):
    """The quantitative lx Sensor restages at restart from the live HA unit."""
    from custom_components.heima.v3.adapters.ha import (
        change_set_snapshot,
        restart_composition,
    )

    path = tmp_path / "restart.sqlite3"
    preview = _stage(_dark_change_set())
    runtime = await start_ha_runtime(path)
    try:
        manifest = await runtime.commit_first_start(
            preview,
            actor_ref="admin",
            operation_id="dark",
            change_set_fingerprint="dark-edit",
            reviewed_fingerprint=preview.impact.fingerprint,
        )
    finally:
        await runtime.aclose()
    restarted = await start_ha_runtime(path)
    try:
        area_registry = SimpleNamespace(async_get=lambda _hass: SimpleNamespace(areas={}))
        monkeypatch.setattr(change_set_snapshot, "import_module", lambda _name: area_registry)
        await restart_composition.restage_first_start_composition(
            SimpleNamespace(states=_lux_states()), restarted
        )
        assert restarted.active_composition.producers.manifest == manifest
        assert (
            restarted.active_composition.records[3].definition_bytes
            == preview.records[3].definition_bytes
        )
    finally:
        await restarted.aclose()


def _successor_preview(base, edit, retained=None, *, also=()):
    from unittest.mock import patch

    from custom_components.heima.v3.adapters.ha import change_set_snapshot
    from custom_components.heima.v3.runtime.change_set_preview import (
        stage_change_set_preview,
    )
    from custom_components.heima.v3.runtime.change_set_staging import stage_change_set
    from custom_components.heima.v3.runtime.successor_change_set import (
        decode_successor_change_set,
    )

    request = {
        "base_composed_generation_id": base.producers.manifest.composed_generation_id,
        "edits": sorted(
            (edit, *also),
            key=lambda e: (e["owner_layer"], e["object_kind"], e["object_id"]),
        ),
    }
    decoded = decode_successor_change_set(request, base)
    area_registry = SimpleNamespace(async_get=lambda _hass: SimpleNamespace(areas={}))
    with patch.object(change_set_snapshot, "import_module", return_value=area_registry):
        snapshot = change_set_snapshot.snapshot_registry_ha(
            SimpleNamespace(states=_lux_states()),
            sensors=decoded.definitions.sensors,
            actuators=decoded.definitions.actuators,
        )
    return stage_change_set_preview(
        stage_change_set(decoded, snapshot),
        labels=reaction_descriptor_labels(),
        active=base,
        stored_layer5=base.records[3],
        layer5_edits=decoded.layer5_edits,
        base_composed_generation_id=request["base_composed_generation_id"],
        **({} if retained is None else {"retained_roots": retained}),
    )


def _fusion_replace(base, change_set, **configuration):
    from custom_components.heima.v3.runtime.object_definition_fingerprint import (
        object_definition_fingerprint,
    )

    payload = copy.deepcopy(
        next(e["payload"] for e in change_set["edits"] if e["object_id"] == "living_dark")
    )
    payload["strategy"]["configuration"].update(configuration)
    rule = base.registry.fusions.by_id["living_dark"]
    return {
        "owner_layer": "layer2",
        "object_kind": "fusion_rule",
        "object_id": "living_dark",
        "operation": "replace",
        "expected_fingerprint": object_definition_fingerprint("fusion_rule", rule),
        "payload": payload,
    }


def test_dark_fusion_threshold_change_impacts_guard_and_reaction_semantically():
    change_set = _dark_change_set()
    base = _stage(change_set)
    preview = _successor_preview(base, _fusion_replace(base, change_set, exit_threshold=60.0))
    assert {
        (entry.consumer_id, entry.classification, entry.cause)
        for entry in preview.impact.entries
        if entry.layer == "layer5"
    } == {
        ("guard_profile:living_occupancy", "semantic_only", "ambient_dark guard"),
        ("living_lights", "semantic_only", "guard"),
    }


def test_guardless_vacancy_has_no_occupancy_or_dark_impact_key():
    change_set = _dark_change_set(power=False, maximum=120)
    profile = next(item for item in change_set["edits"] if item["object_kind"] == "guard_profile")
    profile["payload"]["bindings"] = []
    base = _stage(change_set)
    preview = _successor_preview(base, _fusion_replace(base, change_set, exit_threshold=60.0))
    assert all(entry.layer != "layer5" for entry in preview.impact.entries)


@pytest.mark.spec("CA4-192/S8")
def test_dark_fusion_turned_above_breaks_and_invalidates_the_dependents():
    """Restaging the binding on the candidate fails, so the composed impact is breaking."""
    change_set = _dark_change_set()
    base = _stage(change_set)
    edit = _fusion_replace(
        base, change_set, direction="above", entry_threshold=40.0, exit_threshold=20.0
    )
    preview = _successor_preview(base, edit)
    assert {
        (entry.consumer_id, entry.classification, entry.cause)
        for entry in preview.impact.entries
        if entry.layer == "layer5"
    } == {
        ("guard_profile:living_occupancy", "breaking", "ambient_dark guard"),
        ("living_lights", "breaking", "guard"),
    }
    assert preview.current_invalidated == {
        "layer5:guard_profile:living_occupancy",
        "layer5:living_lights",
    }


@pytest.mark.spec("CA4-192/S11")
@pytest.mark.asyncio
async def test_admin_added_dark_binding_creates_notification_only_generation(tmp_path):
    """A new guard-profile generation adopted by the routine restarts at notification_only."""
    import sqlite3

    from custom_components.heima.v3.runtime.change_set_staging import (
        fingerprint_change_set,
    )
    from custom_components.heima.v3.runtime.object_definition_fingerprint import (
        object_definition_fingerprint,
    )

    path = tmp_path / "s11.sqlite3"
    with_dark = _dark_change_set()
    initial = _dark_change_set(False)
    runtime = await start_ha_runtime(path)
    try:
        preview = _stage(initial)
        await runtime.commit_first_start(
            preview,
            actor_ref="admin",
            operation_id="initial",
            change_set_fingerprint="initial",
            reviewed_fingerprint=preview.impact.fingerprint,
        )
        before = {r: g for r, g, _ in (await runtime.frozen_reaction_authority()).active_modes}
        active = runtime.active_composition
        profile = json.loads(active.records[3].definition_bytes)["guard_profiles"][0]
        payload = next(
            e["payload"] for e in with_dark["edits"] if e["object_kind"] == "guard_profile"
        )
        edit = {
            "owner_layer": "layer5",
            "object_kind": "guard_profile",
            "object_id": profile["guard_profile_id"],
            "operation": "replace",
            "expected_fingerprint": object_definition_fingerprint("guard_profile", profile),
            "payload": payload,
        }
        from tests.v3.support.successor_builders import layer5_replace_reaction

        adopt = layer5_replace_reaction(active, "living_lights")
        candidate = _successor_preview(
            active,
            edit,
            retained=await runtime.retained_reaction_roots(),
            also=(adopt,),
        )
        await runtime.commit_successor(
            candidate,
            base_composed_generation_id=active.producers.manifest.composed_generation_id,
            actor_ref="admin",
            operation_id="add-dark",
            change_set_fingerprint=fingerprint_change_set(
                {
                    "base_composed_generation_id": active.producers.manifest.composed_generation_id,
                    "edits": [edit, adopt],
                }
            ),
            reviewed_fingerprint=candidate.impact.fingerprint,
        )
        modes = {r: (g, m) for r, g, m in (await runtime.frozen_reaction_authority()).active_modes}
        generation, mode = modes["living_lights"]
        assert generation != before["living_lights"]
        assert mode == "notification_only"
        with sqlite3.connect(path) as connection:
            indexes = connection.execute(
                "SELECT generation_index FROM reaction_configurations_v1 "
                "WHERE reaction_id='living_lights' ORDER BY generation_index"
            ).fetchall()
        assert [row[0] for row in indexes] == [0, 1]
        plan = load_routine_plans(runtime.active_composition.records[3])[0]
        assert plan.action_guards[0].capability_id == "ambient_dark"
    finally:
        await runtime.aclose()


def _zone_candidate():
    """Two Rooms, Zone `ground`={living} and `upper`={bed}, an lx hysteresis at `ground`."""
    from custom_components.heima.v3.runtime.core_formula_bootstrap import (
        build_core_formula_registry,
        build_initial_core_unit_registry,
    )
    from custom_components.heima.v3.runtime.declared_context_staging import (
        GuestStayDefaults,
    )
    from custom_components.heima.v3.runtime.numeric_interpretation import (
        NumericInterpretation,
        stage_quantitative_unit_contract,
    )
    from custom_components.heima.v3.runtime.read_binding_inventory import (
        StagedSensorRead,
        StateReadBinding,
    )
    from custom_components.heima.v3.runtime.registry_candidate import (
        RegistryDefinitions,
        RegistryHASnapshot,
        stage_registry_candidate,
    )
    from custom_components.heima.v3.runtime.room_staging import Room
    from custom_components.heima.v3.runtime.sensor_input_staging import (
        stage_sensor_input,
    )
    from custom_components.heima.v3.runtime.sensor_staging import SensorDefinition
    from custom_components.heima.v3.runtime.zone_staging import Zone

    units = build_initial_core_unit_registry()
    ground = Location("zone", zone_id="ground")
    sensor = SensorDefinition(
        stage_sensor_input(
            StagedSensorRead("ground_lux", StateReadBinding("sensor.ground_lux")),
            NumericInterpretation(),
            unit_contract=stage_quantitative_unit_contract(
                source_unit="lx",
                canonical_unit="lx",
                source_unit_authority="ha_state_metadata",
                conversion_ref=None,
                registry=units,
            ),
            expected_unit="lx",
            staged_source_unit="lx",
        ),
        ground,
        "room_signal.illuminance",
    )
    rule = FusionRule(
        "ground_dark",
        (
            FactRef("room_signal.illuminance", ground),
            FactRef("room_signal.dark", ground, previous_cycle=True),
        ),
        FormulaStrategy(
            "numeric.hysteresis_condition.v1",
            {
                "source_unit": "lx",
                "direction": "below",
                "entry_threshold": 20,
                "exit_threshold": 40,
            },
        ),
        "room_signal.dark",
        ground,
    )
    definitions = RegistryDefinitions(
        rooms=(Room("living", None, "Living", 0), Room("bed", None, "Bedroom", 1)),
        zones=(
            Zone("ground", "Ground", frozenset({"living"})),
            Zone("upper", "Upper", frozenset({"bed"})),
        ),
        zone_roles=(),
        openings=(),
        persons=(),
        sensors=(sensor,),
        fusions=(rule,),
        actuators=(),
        declared_context_sources=(),
        guest_stay_defaults=GuestStayDefaults(("living",)),
    )
    snapshot = RegistryHASnapshot({}, (), frozenset(), frozenset(), {}, {"sensor.ground_lux": "lx"})
    return stage_registry_candidate(
        "zone",
        definitions,
        snapshot,
        core_channel_bindings=(),
        formulas=build_core_formula_registry(),
        core_unit_registry=units,
    )


@pytest.mark.parametrize(
    ("subject", "zone_id", "accepted"),
    [
        ("living", "ground", True),  # Zone contains the subject Room
        ("bed", "ground", False),  # Zone exists but does not contain it
        ("living", "missing", False),  # unknown Zone
    ],
)
def test_zone_location_rule_is_membership_exact(subject, zone_id, accepted):
    """MC/DC on the Zone branch of the Location rule (L5 §3.2)."""
    candidate = _zone_candidate()
    binding = {
        "capability_id": "ambient_dark",
        "version": "1",
        "fact_type": "room_signal.dark",
        "where": {"scope": "zone", "zone_id": zone_id},  # archive form
    }

    def call():
        return validate_ambient_dark_binding(
            binding, "/bindings/0", Location("room", room_id=subject), candidate
        )

    if accepted:
        call()
    else:
        with pytest.raises(StagingFailure) as caught:
            call()
        assert (caught.value.code, caught.value.field_path) == (
            "invalid_value",
            "/bindings/0/where",
        )
