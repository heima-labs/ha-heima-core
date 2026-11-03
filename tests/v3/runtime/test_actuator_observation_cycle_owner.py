"""Actuator state/manual event handoff through one ordered loss-free batch."""

import sqlite3
from itertools import pairwise
from types import SimpleNamespace

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_sources import UserActor
from custom_components.heima.v3.contracts.fact_state import state_identity_key
from custom_components.heima.v3.runtime.actuator_observation_cycle_ingress import (
    ActuatorObservationCycleIngress,
)
from custom_components.heima.v3.runtime.actuator_observation_edge import (
    ActuatorObservationEdgeNormalizer,
    CanonicalChannelObservation,
    NormalizedActuatorObservationEdge,
    VerifiedObservationOrigin,
)
from custom_components.heima.v3.runtime.state_acceptance import (
    AppendOrder,
)
from tests.v3.support.actuator_observation_cycle import (
    BARRIER,
    DONE,
    EDGE_WHEN,
    EVENT_STREAM,
    FLOOR,
    ROOM,
)
from tests.v3.support.actuator_observation_cycle import setup as _setup


def _edge(origin="manual", proof="direct_authenticated_command", *, edge_id="edge-1"):
    return NormalizedActuatorObservationEdge(
        "lamp",
        "on_off",
        edge_id,
        "epoch",
        1,
        (("power", "true"),),
        ("power",),
        EDGE_WHEN,
        origin,
        proof,
    )


@pytest.mark.asyncio
async def test_channel_owner_accepts_observation_only_actuator_alongside_bound_channel(
    tmp_path,
):
    owner, _, _, host, runner, lease, _, _, _, _ = _setup(
        tmp_path / "unbound.sqlite3", extra_unbound=True
    )
    try:
        assert (
            owner.initial(
                CanonicalChannelObservation("lamp", "on_off", (("power", "false"),), EDGE_WHEN)
            )
            is not None
        )
    finally:
        runner.abort(lease)
        await host.aclose()


@pytest.mark.asyncio
async def test_unbound_actuator_cannot_hide_missing_bound_channel_event_claim(tmp_path):
    hosts = []
    try:
        with pytest.raises(ValueError, match="exact staged declaration"):
            _setup(
                tmp_path / "missing-manual.sqlite3",
                extra_unbound=True,
                declare_event=False,
                host_sink=hosts,
            )
    finally:
        for host in hosts:
            await host.aclose()


@pytest.mark.asyncio
async def test_canonical_ingress_pairs_manual_change_after_barrier_baseline(tmp_path):
    owner, _, queue, host, runner, lease, states, events, claim, _ = _setup(
        tmp_path / "ingress.sqlite3"
    )
    normalizer = ActuatorObservationEdgeNormalizer()
    ingress = ActuatorObservationCycleIngress(normalizer, owner, owner._coordinator, lease)
    baseline = CanonicalChannelObservation("lamp", "on_off", (("power", "false"),), EDGE_WHEN)
    changed = CanonicalChannelObservation("lamp", "on_off", (("power", "true"),), EDGE_WHEN)
    try:
        first = ingress.observe(baseline, VerifiedObservationOrigin("unknown", "none"))
        assert first is not None and first.fact.when == BARRIER
        assert ingress.observe(baseline, VerifiedObservationOrigin("unknown", "none")) is None
        second = ingress.observe(
            changed,
            VerifiedObservationOrigin("manual", "direct_authenticated_command"),
            user_actor=UserActor("resident", False),
        )
        assert second is not None and second.fact.when == BARRIER
        assert second.fact.value["changed_facets"] == ("power",)
        (event,) = events.records(EVENT_STREAM)
        assert event.fact.when == second.fact.when
        assert event.fact.value["control_edge_id"] == second.fact.value["control_edge_id"]
        assert len(states.records(state_identity_key(claim.fact_type, ROOM))) == 2
        assert len(queue.pending_orders) == 3
        ingress.unavailable("lamp", "on_off")
        assert not normalizer.has_baseline("lamp", "on_off")
        recovered = ingress.observe(baseline, VerifiedObservationOrigin("unknown", "none"))
        assert recovered is not None and recovered.fact.value["origin"] == "initial"
        assert len(events.records(EVENT_STREAM)) == 1
    finally:
        runner.abort(lease)
        await host.aclose()


@pytest.mark.asyncio
@settings(max_examples=12, suppress_health_check=[HealthCheck.function_scoped_fixture])
@given(st.lists(st.booleans(), min_size=1, max_size=8))
async def test_canonical_ingress_emits_only_adjacent_physical_changes(tmp_path, reports):
    owner, _, _, host, runner, lease, states, events, claim, _ = _setup(
        tmp_path / "property.sqlite3"
    )
    ingress = ActuatorObservationCycleIngress(
        ActuatorObservationEdgeNormalizer(), owner, owner._coordinator, lease
    )
    try:
        for value in reports:
            ingress.observe(
                CanonicalChannelObservation(
                    "lamp",
                    "on_off",
                    (("power", "true" if value else "false"),),
                    EDGE_WHEN,
                ),
                VerifiedObservationOrigin("unknown", "none"),
            )
        changed_count = sum(left != right for left, right in pairwise(reports))
        assert len(states.records(state_identity_key(claim.fact_type, ROOM))) == 1 + changed_count
        assert events.records(EVENT_STREAM) == ()
    finally:
        runner.abort(lease)
        await host.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("case", "error"),
    [
        ("future", ValueError),
        ("unknown_channel", ValueError),
        ("missing_actor", ValueError),
        ("nonmanual_actor", ValueError),
        ("invalid_actor", TypeError),
    ],
)
async def test_canonical_ingress_rejects_invalid_report_and_blocks_cycle(tmp_path, case, error):
    owner, _, _, host, runner, lease, _, _, _, _ = _setup(tmp_path / f"{case}.sqlite3")
    ingress = ActuatorObservationCycleIngress(
        ActuatorObservationEdgeNormalizer(), owner, owner._coordinator, lease
    )
    baseline = CanonicalChannelObservation("lamp", "on_off", (("power", "false"),), EDGE_WHEN)
    changed = CanonicalChannelObservation("lamp", "on_off", (("power", "true"),), EDGE_WHEN)
    try:
        if case != "unknown_channel":
            ingress.observe(baseline, VerifiedObservationOrigin("unknown", "none"))
        with pytest.raises(error):
            if case == "future":
                ingress.observe(
                    CanonicalChannelObservation("lamp", "on_off", (("power", "true"),), DONE),
                    VerifiedObservationOrigin("unknown", "none"),
                )
            elif case == "unknown_channel":
                ingress.observe(
                    CanonicalChannelObservation(
                        "stranger", "on_off", (("power", "true"),), EDGE_WHEN
                    ),
                    VerifiedObservationOrigin("unknown", "none"),
                )
            else:
                ingress.observe(
                    changed,
                    VerifiedObservationOrigin(
                        "manual" if case == "missing_actor" else "unknown",
                        "direct_authenticated_command" if case == "missing_actor" else "none",
                    ),
                    user_actor=(
                        UserActor("resident", False)
                        if case == "nonmanual_actor"
                        else object()
                        if case == "invalid_actor"
                        else None
                    ),
                )
        assert ingress.blocked
        with pytest.raises(RuntimeError, match="blocked"):
            ingress.observe(baseline, VerifiedObservationOrigin("unknown", "none"))
    finally:
        runner.abort(lease)
        await host.aclose()


@pytest.mark.asyncio
async def test_manual_state_and_event_enter_one_ordered_durable_batch(tmp_path):
    path = tmp_path / "paired.sqlite3"
    owner, batch, queue, host, runner, lease, state_buffer, events, claim, _ = _setup(path)
    try:
        state = owner.changed(_edge(), user_actor=UserActor("resident", False))
        (event,) = events.records(EVENT_STREAM)
        assert state.order == AppendOrder(lease.state.cycle_id, 1)
        assert event.candidate.order == AppendOrder(lease.state.cycle_id, 2)
        assert state.fact.when == event.fact.when == EDGE_WHEN
        assert (
            state.fact.value["control_edge_id"] == event.fact.value["control_edge_id"] == "edge-1"
        )
        assert state_buffer.records(state_identity_key(claim.fact_type, ROOM)) == (state,)
        assert queue.pending_orders == (state.order, event.candidate.order)
        runner.capture_after_intake(lease)
        completed = runner.complete(lease, ())
        batch.seal(completed, completed_at=DONE)
        async with host.exclusive():
            attempt = batch.dispatch()
            completion = await host.wait(attempt)
            assert completion.error is None
            batch.settle(attempt, completion)
        with sqlite3.connect(path) as connection:
            assert connection.execute(
                "SELECT ordinal, kind FROM cycle_facts_v1 ORDER BY ordinal"
            ).fetchall() == [(1, "state"), (2, "event")]
    finally:
        await host.aclose()


@pytest.mark.asyncio
async def test_nonmanual_and_initial_forward_state_only_in_instant_order(tmp_path):
    owner, _, queue, host, runner, lease, _, events, _, _ = _setup(tmp_path / "state.sqlite3")
    try:
        first = owner.changed(_edge("unknown", "none"))
        initial = owner.initial(
            CanonicalChannelObservation("lamp", "on_off", (("power", "true"),), FLOOR)
        )
        assert first.fact.when == EDGE_WHEN
        assert first.fact.value["control_edge_id"] is None
        assert initial is not None and initial.fact.when == BARRIER
        assert queue.pending_orders == (first.order, initial.order)
        assert events.records(EVENT_STREAM) == ()
        runner.abort(lease)
    finally:
        await host.aclose()


@pytest.mark.asyncio
async def test_missing_manual_event_claim_rejects_owner_before_any_append(tmp_path):
    hosts = []
    try:
        with pytest.raises(ValueError, match="exact staged declaration"):
            _setup(tmp_path / "missing.sqlite3", declare_event=False, host_sink=hosts)
    finally:
        for host in hosts:
            await host.aclose()


@pytest.mark.asyncio
async def test_bad_manual_actor_blocks_owner_after_state_handoff(tmp_path):
    owner, _, queue, host, runner, lease, _, events, _, _ = _setup(tmp_path / "actor.sqlite3")
    try:
        with pytest.raises(ValueError, match="authenticated UserActor"):
            owner.changed(_edge())
        assert queue.pending_orders == (AppendOrder(lease.state.cycle_id, 1),)
        assert events.records(EVENT_STREAM) == ()
        with pytest.raises(RuntimeError, match="blocked"):
            owner.changed(_edge(edge_id="edge-2"), user_actor=UserActor("resident", False))
        runner.abort(lease)
    finally:
        await host.aclose()


@pytest.mark.asyncio
@settings(max_examples=3, suppress_health_check=[HealthCheck.function_scoped_fixture])
@given(st.sampled_from(("manual", "unknown", "external_automation")))
async def test_origin_property_event_iff_verified_manual(tmp_path, origin):
    owner, _, _, host, runner, lease, _, events, _, _ = _setup(
        tmp_path / f"origin-{origin}.sqlite3"
    )
    proof = {
        "manual": "approved_physical_control",
        "unknown": "none",
        "external_automation": "automation_execution",
    }[origin]
    try:
        state = owner.changed(_edge(origin, proof))
        assert (len(events.records(EVENT_STREAM)) == 1) == (origin == "manual")
        assert state.fact.value["control_edge_id"] == ("edge-1" if origin == "manual" else None)
        runner.abort(lease)
    finally:
        await host.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("value", [{"control_edge_id": "other-edge"}, {}, ("not", "a", "map")])
async def test_manual_state_without_its_edge_id_blocks_before_forwarding(tmp_path, value):
    """The two deferred I2b forwarding mutants: a manual state must name its own edge."""
    owner, _, queue, host, runner, lease, _, events, _, _ = _setup(tmp_path / "edge-id.sqlite3")
    admission = owner._admission

    class LosingAdmission:
        def changed(self, lease, edge):
            transition = admission.changed(lease, edge)
            return SimpleNamespace(fact=SimpleNamespace(when=transition.fact.when, value=value))

    owner._admission = LosingAdmission()
    try:
        with pytest.raises(ValueError, match="control edge id"):
            owner.changed(_edge(), user_actor=UserActor("resident", False))
        assert events.records(EVENT_STREAM) == ()
        with pytest.raises(RuntimeError, match="blocked"):
            owner.changed(_edge(edge_id="edge-2"), user_actor=UserActor("resident", False))
        runner.abort(lease)
    finally:
        await host.aclose()
