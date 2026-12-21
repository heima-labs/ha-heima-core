"""The Fusion DAG publishes each committed ancestor before its descendants."""

from dataclasses import dataclass, replace
from types import MappingProxyType

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_sources import FactSourceFingerprint
from custom_components.heima.v3.contracts.fact_state import state_identity_key
from custom_components.heima.v3.contracts.generations import (
    ComposedGenerationManifest,
    LayerGenerationRef,
)
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.contracts.timing import Window
from custom_components.heima.v3.runtime.clock import CycleClock, ExecutionClockReading
from custom_components.heima.v3.runtime.cycle_runner import Layer01CycleRunner
from custom_components.heima.v3.runtime.fusion_cutover import FusionCutoverState
from custom_components.heima.v3.runtime.fusion_cycle import FusionCycleOwner
from custom_components.heima.v3.runtime.fusion_deadline_cycle import run_fusion_deadline_cycle
from custom_components.heima.v3.runtime.fusion_stability import (
    FusionDeadline,
    FusionStabilityState,
)
from custom_components.heima.v3.runtime.fusion_staging import (
    DirectStrategy,
    FactRef,
    FusionRule,
    stage_fusion_candidates,
)
from custom_components.heima.v3.runtime.mapping_interpretation import stage_mapping_interpretation
from custom_components.heima.v3.runtime.previous_cycle import PreviousCycleOwner
from custom_components.heima.v3.runtime.read_binding_inventory import (
    StagedSensorRead,
    StateReadBinding,
)
from custom_components.heima.v3.runtime.room_staging import Room
from custom_components.heima.v3.runtime.sensor_input_staging import stage_sensor_input
from custom_components.heima.v3.runtime.sensor_staging import (
    SensorDefinition,
    stage_sensor_candidates,
)
from custom_components.heima.v3.runtime.state_acceptance import StateAcceptanceCoordinator
from custom_components.heima.v3.runtime.state_producers import (
    FixedStateProducerRegistration,
    VariableRouteStateProducerRegistration,
    prepare_state_producer_generation,
)
from custom_components.heima.v3.runtime.timing import AtJobScheduler
from custom_components.heima.v3.runtime.timing_clock import ClockSample, TimingClock
from custom_components.heima.v3.runtime.topology_staging import stage_topology
from custom_components.heima.v3.runtime.zone_staging import stage_zones
from tests.v3.support.room_builders import stage_test_rooms

WHERE = Location("casa")
WHEN = "2026-10-23T12:00:00.000000+00:00"
NEXT = "2026-10-23T12:00:05.000000+00:00"


@dataclass
class _Handle:
    callback: object
    cancelled: bool = False

    def cancel(self):
        self.cancelled = True

    def fire(self):
        self.callback()


class _Timer:
    def __init__(self):
        self.handles = []

    def call_later(self, seconds, callback):
        handle = _Handle(callback)
        self.handles.append((seconds, handle))
        return handle


def _setup(
    *,
    dwell=None,
    value=True,
    capture=True,
    independent=False,
    missing_input=False,
    missing_output=False,
    generation_id="g",
):
    rooms = stage_test_rooms((Room("living", "living", "Living", 0),), ha_area_names={})
    zones = stage_zones((), (), rooms=rooms)
    sensor = SensorDefinition(
        stage_sensor_input(
            StagedSensorRead("motion", StateReadBinding("binary_sensor.motion")),
            stage_mapping_interpretation({"on": True}, default=False),
        ),
        WHERE,
        "sensor.value",
    )
    sensors = stage_sensor_candidates(
        (sensor,), rooms=rooms, zones=zones, topology=stage_topology((), rooms=rooms)
    )
    a = FusionRule(
        "a", (FactRef("sensor.value", WHERE),), DirectStrategy(), "fusion.a", WHERE, dwell
    )
    b = FusionRule("b", (FactRef("fusion.a", WHERE),), DirectStrategy(), "fusion.b", WHERE)
    c = FusionRule("c", (FactRef("sensor.value", WHERE),), DirectStrategy(), "fusion.c", WHERE)
    candidate = stage_fusion_candidates(
        (b, a, c) if independent else (b, a), sensors=sensors, rooms=rooms, zones=zones
    )
    fusion_ids = ("a", "b", "c") if independent else ("a", "b")
    claims = {claim.fact_type: claim for claim in candidate.producers.state_claims}
    manifest = ComposedGenerationManifest(
        generation_id,
        None,
        tuple(
            LayerGenerationRef(layer, layer, layer + "-fp")
            for layer in ("layer2", "layer3", "layer4", "layer5", "layer6")
        ),
        "impact",
        (),
        "system",
        WHEN,
    )
    prepared = prepare_state_producer_generation(
        manifest,
        candidate.producers,
        (
            FixedStateProducerRegistration(
                claims["sensor.value"],
                FactSourceFingerprint("sensor", "motion", None, "heima", "semantic", None),
            ),
        ),
        variable_registrations=tuple(
            VariableRouteStateProducerRegistration(
                claims[f"fusion.{fusion_id}"],
                FactSourceFingerprint("analyzer", fusion_id, None, "heima", "semantic", None),
            )
            for fusion_id in fusion_ids
        ),
    )

    def read_active():
        return prepared

    fixed = prepared.bind(claims["sensor.value"], read_active)
    outputs = {
        fusion_id: prepared.bind_variable(claims[f"fusion.{fusion_id}"], read_active)
        for fusion_id in fusion_ids
    }
    input_ports = {(claims["sensor.value"].fact_type, WHERE): fixed}
    input_ports.update(
        {
            (claims[f"fusion.{fusion_id}"].fact_type, WHERE): port
            for fusion_id, port in outputs.items()
        }
    )
    if missing_input:
        del input_ports[("sensor.value", WHERE)]
    if missing_output:
        del outputs["b"]
    states = StateAcceptanceCoordinator(read_active, lambda _diagnostics: None)
    cycle = states.begin_cycle(WHEN, "cycle")
    states.accept(cycle, fixed, value=value, confidence=0.8)
    if capture:
        states.capture_input_barrier(cycle)
    timer = _Timer()
    forwarded = []
    deadlines = []
    owner = FusionCycleOwner(
        candidate,
        states=states,
        scheduler=AtJobScheduler(timer),
        input_producers=input_ports,
        output_producers=outputs,
        formulas=None,
        forward=forwarded.append,
        on_deadline=lambda fusion_id, deadline: deadlines.append((fusion_id, deadline)),
    )
    return owner, states, cycle, timer, forwarded, deadlines, fixed


def _run(
    owner, cycle, *, when=WHEN, now=0.0, callback=None, fusion_id=None, force_reassert=frozenset()
):
    return owner.run(
        cycle,
        PreviousCycleOwner(()).snapshot(),
        now_seconds=now,
        clock=ExecutionClockReading(when, when),
        callback=callback,
        fusion_id=fusion_id,
        force_reassert=force_reassert,
    )


def test_full_dag_forwards_ancestor_before_descendant_in_one_cycle():
    owner, states, cycle, timer, forwarded, deadlines, fixed = _setup()
    result = _run(owner, cycle)
    assert [transition.fact.fact_type for transition in result.transitions] == [
        "fusion.a",
        "fusion.b",
    ]
    assert result.transitions == tuple(forwarded)
    assert states.current(state_identity_key("fusion.b", WHERE)).fact.value is True
    assert timer.handles == []
    assert result.unrepresentable == result.producer_contract_violations == ()


def test_force_reasserts_unchanged_fusion_candidate_once():
    owner, states, cycle, _, forwarded, _, _ = _setup()
    first = _run(owner, cycle)
    states.complete_cycle(cycle)
    next_cycle = states.begin_cycle(NEXT, "next")
    states.capture_input_barrier(next_cycle)
    forced = _run(owner, next_cycle, when=NEXT, force_reassert=frozenset({"b"}))
    assert [item.fact.fact_type for item in forced.transitions] == ["fusion.b"]
    assert forced.transitions[0].fact.value == first.transitions[1].fact.value
    assert (
        forced.transitions[0].fact.how.source.configuration_fingerprint
        == first.transitions[1].fact.how.source.configuration_fingerprint
    )
    assert forced.transitions[0] == forwarded[-1]
    assert _run(owner, next_cycle, when=NEXT).transitions == ()


def test_force_waits_for_pending_fusion_deadline():
    owner, states, cycle, timer, _, _, _ = _setup(dwell=Window(10))
    initial = _run(owner, cycle, force_reassert=frozenset({"a"}))
    assert all(item.fact.fact_type != "fusion.a" for item in initial.transitions)
    assert len(timer.handles) == 1
    states.complete_cycle(cycle)
    next_cycle = states.begin_cycle(NEXT, "next")
    states.capture_input_barrier(next_cycle)
    waiting = _run(owner, next_cycle, when=NEXT, now=5.0, force_reassert=frozenset({"a"}))
    assert all(item.fact.fact_type != "fusion.a" for item in waiting.transitions)
    assert len(timer.handles) == 1


def test_cutover_installs_retained_dwell_for_new_generation_callback():
    owner, states, cycle, timer, forwarded, deadlines, fixed = _setup(
        dwell=Window(5), generation_id="new"
    )
    pending = FusionDeadline("dwell", 5.0, 1, "new")
    cutover = FusionCutoverState(
        MappingProxyType({"a": FusionStabilityState("new", 1, True, pending)}), ()
    )
    owner.install_cutover_state(cutover, "new")
    result = _run(owner, cycle, now=5.0, callback=pending, fusion_id="a")
    assert [transition.fact.fact_type for transition in result.transitions] == [
        "fusion.a",
        "fusion.b",
    ]
    assert all(transition.fact.how.available for transition in result.transitions)
    assert timer.handles == []
    assert (
        owner.run(
            cycle,
            PreviousCycleOwner(()).snapshot(),
            now_seconds=5.0,
            clock=ExecutionClockReading(WHEN, WHEN),
            callback=FusionDeadline("dwell", 5.0, 1, "old"),
            fusion_id="a",
        ).transitions
        == ()
    )


def test_cutover_install_rejects_wrong_generation_rule_and_late_replacement():
    owner, states, cycle, timer, forwarded, deadlines, fixed = _setup(generation_id="new")
    empty = FusionCutoverState(MappingProxyType({}), ())
    for cutover in (
        FusionCutoverState(MappingProxyType({"missing": FusionStabilityState("new")}), ()),
        FusionCutoverState(MappingProxyType({"a": FusionStabilityState("old")}), ()),
        FusionCutoverState(
            MappingProxyType(
                {"a": FusionStabilityState("new", 1, True, FusionDeadline("dwell", 5, 1, "old"))}
            ),
            (),
        ),
    ):
        with pytest.raises(ValueError):
            owner.install_cutover_state(cutover, "new")
    owner.install_cutover_state(empty, "new")
    with pytest.raises(RuntimeError, match="only be installed once"):
        owner.install_cutover_state(empty, "new")
    _run(owner, cycle)
    with pytest.raises(RuntimeError, match="only be installed once"):
        owner.install_cutover_state(empty, "new")


def test_runtime_state_accessor_is_read_only_and_tracks_installed_state():
    owner, *_ = _setup(generation_id="new")
    view = owner.runtime_state
    assert dict(view) == {}
    state = FusionStabilityState("new")
    owner.install_cutover_state(FusionCutoverState(MappingProxyType({"a": state}), ()), "new")
    view = owner.runtime_state
    assert view["a"] is state
    with pytest.raises(TypeError):
        view["a"] = FusionStabilityState("other")


def test_cutover_generation_mismatch_rejects_cycle_before_evaluation():
    owner, states, cycle, timer, forwarded, deadlines, fixed = _setup(generation_id="new")
    owner.install_cutover_state(FusionCutoverState(MappingProxyType({}), ()), "other")
    with pytest.raises(ValueError, match="differs from installed"):
        _run(owner, cycle)
    assert forwarded == []


def test_cutover_cannot_install_after_first_cycle_without_prior_install():
    owner, states, cycle, timer, forwarded, deadlines, fixed = _setup()
    _run(owner, cycle)
    with pytest.raises(RuntimeError, match="before evaluation"):
        owner.install_cutover_state(FusionCutoverState(MappingProxyType({}), ()), "g")


@given(token=st.integers(min_value=1, max_value=20), due=st.integers(min_value=0, max_value=10))
@settings(max_examples=15)
def test_property_rebased_dwell_token_and_due_survive_owner_install(token, due):
    owner, states, cycle, timer, forwarded, deadlines, fixed = _setup(
        dwell=Window(5), generation_id="new"
    )
    pending = FusionDeadline("dwell", float(due), token, "new")
    owner.install_cutover_state(
        FusionCutoverState(
            MappingProxyType({"a": FusionStabilityState("new", token, True, pending)}), ()
        ),
        "new",
    )
    result = _run(owner, cycle, now=float(due), callback=pending, fusion_id="a")
    assert [transition.fact.fact_type for transition in result.transitions] == [
        "fusion.a",
        "fusion.b",
    ]
    assert not timer.handles


def test_dwell_callback_recomputes_root_and_its_descendant():
    owner, states, cycle, timer, forwarded, deadlines, fixed = _setup(dwell=Window(5))
    initial = _run(owner, cycle)
    assert [item.fact.fact_type for item in initial.transitions] == ["fusion.b"]
    assert initial.transitions[0].fact.how.available is False
    assert len(timer.handles) == 1
    states.complete_cycle(cycle)
    next_cycle = states.begin_cycle(NEXT, "next")
    states.capture_input_barrier(next_cycle)
    timer.handles[0][1].fire()
    assert deadlines[0][0] == "a"
    root, deadline = deadlines[0]
    result = _run(owner, next_cycle, when=NEXT, now=5.0, callback=deadline, fusion_id=root)
    assert [item.fact.fact_type for item in result.transitions] == ["fusion.a", "fusion.b"]
    assert all(item.fact.how.available for item in result.transitions)
    assert (
        _run(owner, next_cycle, when=NEXT, now=5.0, callback=deadline, fusion_id=root).transitions
        == ()
    )


def test_dwell_callback_withdraws_stale_candidate_after_input_becomes_unavailable():
    owner, states, cycle, timer, forwarded, deadlines, fixed = _setup(dwell=Window(5))
    _run(owner, cycle)
    states.complete_cycle(cycle)
    next_cycle = states.begin_cycle(NEXT, "next")
    states.accept(next_cycle, fixed, value=True, confidence=None, available=False)
    states.capture_input_barrier(next_cycle)
    timer.handles[0][1].fire()
    root, deadline = deadlines[0]
    result = _run(owner, next_cycle, when=NEXT, now=5.0, callback=deadline, fusion_id=root)
    assert all(not item.fact.how.available for item in result.transitions)
    assert states.current(state_identity_key("fusion.a", WHERE)).fact.how.available is False
    assert len(timer.handles) == 1
    assert (
        _run(owner, next_cycle, when=NEXT, now=5.0, callback=deadline, fusion_id=root).transitions
        == ()
    )


def test_delivered_deadline_uses_runner_lease_and_seals_final_fusion_outputs():
    owner, states, cycle, timer, forwarded, deadlines, fixed = _setup(dwell=Window(5))
    _run(owner, cycle)
    states.complete_cycle(cycle)
    source = _ClockSource((ClockSample(NEXT, 5_000_000_000),))
    clock = TimingClock(
        CycleClock(WHEN), source, AtJobScheduler(_Timer()), lambda _: None, lambda _: None
    )
    keys = (state_identity_key("fusion.a", WHERE), state_identity_key("fusion.b", WHERE))
    previous = PreviousCycleOwner(keys)
    runner = Layer01CycleRunner(clock, states, previous, lambda _: None)
    timer.handles[0][1].fire()
    root, deadline = deadlines[0]
    result = run_fusion_deadline_cycle(
        runner, owner, root, deadline, now_seconds=5.0, correlation_id="deadline"
    )
    assert [item.fact.fact_type for item in result.transitions] == ["fusion.a", "fusion.b"]
    assert all(previous.snapshot().read(key) is states.current(key).fact for key in keys)
    assert result.transitions == tuple(forwarded[-2:])
    with pytest.raises(RuntimeError, match="No evaluation cycle"):
        states.require_input_barrier(cycle)


def test_failed_deadline_cycle_aborts_without_sealing_previous_view():
    owner, states, cycle, timer, forwarded, deadlines, fixed = _setup(dwell=Window(5))
    _run(owner, cycle)
    states.complete_cycle(cycle)
    source = _ClockSource(
        (
            ClockSample(NEXT, 5_000_000_000),
            ClockSample("2026-10-23T12:00:06.000000+00:00", 6_000_000_000),
        )
    )
    clock = TimingClock(
        CycleClock(WHEN), source, AtJobScheduler(_Timer()), lambda _: None, lambda _: None
    )
    previous = PreviousCycleOwner(())
    runner = Layer01CycleRunner(clock, states, previous, lambda _: None)
    timer.handles[0][1].fire()
    root, deadline = deadlines[0]
    with pytest.raises(ValueError, match="finite monotonic"):
        run_fusion_deadline_cycle(
            runner, owner, root, deadline, now_seconds=-1.0, correlation_id="bad"
        )
    assert previous.snapshot().records == {}
    retry = runner.begin("retry")
    runner.abort(retry)


class _ClockSource:
    def __init__(self, samples):
        self._samples = iter(samples)

    def sample(self):
        return next(self._samples)


def test_targeted_callback_excludes_independent_rule_and_old_generation():
    owner, states, cycle, timer, forwarded, deadlines, fixed = _setup(
        dwell=Window(5), independent=True
    )
    initial = _run(owner, cycle)
    assert [item.fact.fact_type for item in initial.transitions] == ["fusion.b", "fusion.c"]
    assert states.current(state_identity_key("fusion.c", WHERE)).fact.value is True
    states.complete_cycle(cycle)
    next_cycle = states.begin_cycle(NEXT, "next")
    states.accept(next_cycle, fixed, value=False, confidence=0.8)
    states.capture_input_barrier(next_cycle)
    timer.handles[0][1].fire()
    root, deadline = deadlines[0]
    assert (
        _run(
            owner,
            next_cycle,
            when=NEXT,
            now=5.0,
            callback=replace(deadline, generation_id="old"),
            fusion_id=root,
        ).transitions
        == ()
    )
    assert len(timer.handles) == 1
    result = _run(owner, next_cycle, when=NEXT, now=5.0, callback=deadline, fusion_id=root)
    assert result.transitions == ()
    assert states.current(state_identity_key("fusion.c", WHERE)).fact.value is True


def test_removed_rule_deadline_from_old_generation_is_ignored():
    owner, states, cycle, timer, forwarded, deadlines, fixed = _setup()
    stale = FusionDeadline("dwell", 5.0, 1, "old-generation")

    assert _run(owner, cycle, callback=stale, fusion_id="removed-rule").transitions == ()
    assert _run(owner, cycle).transitions
    with pytest.raises(ValueError, match="staged rule and deadline"):
        _run(
            owner,
            cycle,
            callback=replace(stale, generation_id="g"),
            fusion_id="removed-rule",
        )


def test_dag_requires_frozen_intake_barrier_and_same_cycle_clock():
    owner, states, cycle, timer, forwarded, deadlines, fixed = _setup(capture=False)
    with pytest.raises(RuntimeError, match="captured intake barrier"):
        _run(owner, cycle)
    states.capture_input_barrier(cycle)
    with pytest.raises(ValueError, match="paired clock"):
        _run(owner, cycle, when=NEXT)
    assert _run(owner, cycle).transitions


def test_owner_rejects_incomplete_staged_port_bindings():
    with pytest.raises(ValueError, match="input ports"):
        _setup(missing_input=True)
    with pytest.raises(ValueError, match="output ports"):
        _setup(missing_output=True)


@settings(max_examples=12)
@given(st.booleans())
def test_property_direct_chain_preserves_boolean_and_order(value):
    owner, states, cycle, timer, forwarded, deadlines, fixed = _setup(value=value)
    result = _run(owner, cycle)
    assert tuple(item.fact.value for item in result.transitions) == (value, value)
    assert tuple(item.fact.fact_type for item in forwarded) == ("fusion.a", "fusion.b")
