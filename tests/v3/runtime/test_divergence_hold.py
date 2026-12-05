"""Origin-independent hold safety and temporal transition checks."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from re import fullmatch
from types import SimpleNamespace

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.instants import format_instant
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.contracts.payloads import PayloadErrorCode, PayloadValidationError
from custom_components.heima.v3.contracts.timing import Window
from custom_components.heima.v3.runtime import divergence_hold_event
from custom_components.heima.v3.runtime.active_cycle_execution import ActiveCycleExecutionOwner
from custom_components.heima.v3.runtime.actuator_observation_edge import (
    NormalizedActuatorObservationEdge,
)
from custom_components.heima.v3.runtime.divergence_hold import (
    ConfirmedChannelTarget,
    DivergenceHoldManager,
)
from custom_components.heima.v3.runtime.divergence_hold_event import (
    emit_hold_transition,
)
from custom_components.heima.v3.runtime.event_claim_admission import ProducerDiagnosticLedger
from custom_components.heima.v3.runtime.fact_retry_queue import FactRetryQueue
from custom_components.heima.v3.runtime.pending_facts import prepare_pending_fact
from custom_components.heima.v3.runtime.queue_loss import (
    GLOBAL_LOSS_RESERVE_BYTES,
    LossStreamBinding,
)
from custom_components.heima.v3.runtime.state_acceptance import AppendOrder

WHEN = format_instant(datetime(2026, 10, 31, 10, tzinfo=UTC))
KEY = ("light-1", "on_off")


def manager() -> DivergenceHoldManager:
    return DivergenceHoldManager(frozenset({KEY}), "actuator-generation")


def target(*, revision: int = 2, duration: float = 30) -> ConfirmedChannelTarget:
    return ConfirmedChannelTarget(
        *KEY,
        "reaction-1",
        "reaction-generation",
        "activation-1",
        "target-fingerprint",
        (("power", "true"),),
        "epoch-1",
        revision,
        Window(duration),
    )


def edge(
    *,
    revision: int = 3,
    value: str = "false",
    epoch: str = "epoch-1",
    origin: str = "unknown",
    proof: str = "none",
    when: str = WHEN,
) -> NormalizedActuatorObservationEdge:
    return NormalizedActuatorObservationEdge(
        *KEY,
        "edge-" + str(revision),
        epoch,
        revision,
        (("power", value),),
        ("power",),
        when,
        origin,
        proof,
    )


def test_reconfigure_keeps_live_hold_deadline_and_updates_view_fingerprint():
    added = ("light-2", "on_off")
    removed = ("light-3", "on_off")
    holds = DivergenceHoldManager(frozenset({KEY, removed}), "old-generation")
    holds.confirm(target())
    opened = holds.observe(edge())
    assert opened is not None
    assert holds.live_holds[0].last_operation_id == opened.operation_id
    old_view = holds.view()
    holds.reconfigure(frozenset({KEY, added}), "new-generation")
    view = holds.view()
    assert view.entries == (opened.entry,)
    assert view.entries[0].expires_at == opened.entry.expires_at
    assert view.actuator_generation_fingerprint == "new-generation"
    assert view.fingerprint != old_view.fingerprint
    holds.confirm(replace(target(), actuator_id=added[0]))
    with pytest.raises(ValueError, match="live hold"):
        holds.reconfigure(frozenset({added}), "later-generation")
    assert holds.view() == view


def test_reconfigure_forgets_target_on_removed_channel():
    removed = ("light-3", "on_off")
    holds = DivergenceHoldManager(frozenset({KEY, removed}), "old-generation")
    holds.confirm(replace(target(), actuator_id=removed[0]))
    holds.reconfigure(frozenset({KEY}), "new-generation")
    holds.reconfigure(frozenset({KEY, removed}), "later-generation")
    assert holds.observe(replace(edge(), actuator_id=removed[0])) is None


def test_reconfigure_preserves_target_on_unchanged_channel():
    holds = manager()
    holds.confirm(target())
    holds.reconfigure(frozenset({KEY}), "new-generation")
    opened = holds.observe(edge())
    assert opened is not None and opened.event == "activated"


@pytest.mark.parametrize(
    ("confirmed", "epoch", "revision", "origin", "value", "opens"),
    [
        (False, "epoch-1", 3, "unknown", "false", False),
        (True, "older-epoch", 3, "unknown", "false", False),
        (True, "epoch-1", 2, "unknown", "false", False),
        (True, "epoch-1", 3, "heima", "false", False),
        (True, "epoch-1", 3, "unknown", "true", False),
        (True, "epoch-1", 3, "unknown", "false", True),
    ],
)
def test_divergence_decision_table(
    confirmed: bool,
    epoch: str,
    revision: int,
    origin: str,
    value: str,
    opens: bool,
) -> None:
    holds = manager()
    if confirmed:
        holds.confirm(target())
    transition = holds.observe(edge(epoch=epoch, revision=revision, origin=origin, value=value))
    assert (transition is not None) is opens
    assert bool(holds.view().entries) is opens
    if transition is not None:
        assert transition.event == "activated"
        assert transition.entry.divergent_facets == ("power",)
        assert transition.entry.scope == "channel"


def test_fixed_deadline_stale_expiry_and_convergence() -> None:
    holds = manager()
    holds.confirm(target(duration=30))
    opened = holds.observe(edge())
    assert opened is not None
    assert fullmatch(r"[0-9a-f]{32}", opened.operation_id)
    assert fullmatch(r"[0-9a-f]{32}", opened.entry.hold_id)
    assert opened.entry.release_owner_activation_id == "activation-1"
    assert opened.target == target(duration=30)
    assert opened.observed_facets == (("power", "false"),)
    assert opened.observed_revision == 3 and opened.observed_at == WHEN
    assert opened.entry.expires_at == format_instant(
        datetime(2026, 10, 31, 10, tzinfo=UTC) + timedelta(seconds=30)
    )
    assert holds.expire(KEY, "stale-hold", WHEN) is None
    assert holds.view().entries == (opened.entry,)
    converged = holds.observe(edge(revision=4, value="true"))
    assert converged is not None and converged.event == "converged"
    assert fullmatch(r"[0-9a-f]{32}", converged.operation_id)
    assert converged.entry == opened.entry and converged.target == opened.target
    assert converged.observed_facets == (("power", "true"),)
    assert converged.observed_revision == 4 and converged.observed_at == WHEN
    assert holds.view().entries == ()
    assert holds.expire(KEY, opened.entry.hold_id, WHEN) is None


def test_later_distinct_edge_updates_without_extending_boundary() -> None:
    holds = manager()
    holds.confirm(
        replace(target(), expected_facets=(("power", "true"), ("vendor_mode", '"bright"')))
    )
    first = holds.observe(
        replace(edge(), observed_facets=(("power", "false"), ("vendor_mode", '"bright"')))
    )
    assert first is not None
    frozen = holds.view()
    # The generic manager must retain one deadline when another registered
    # facet later diverges; current core-light staging has only power.
    changed = NormalizedActuatorObservationEdge(
        *KEY,
        "edge-4",
        "epoch-1",
        4,
        (("power", "false"), ("vendor_mode", '"dim"')),
        ("vendor_mode",),
        WHEN,
        "unknown",
        "none",
    )
    updated = holds.observe(changed)
    assert updated is not None and updated.event == "updated"
    assert fullmatch(r"[0-9a-f]{32}", updated.operation_id)
    assert holds.live_holds[0].last_operation_id == updated.operation_id
    assert updated.operation_id != first.operation_id
    assert updated.entry == holds.view().entries[0]
    assert updated.target == first.target
    assert updated.observed_facets == changed.observed_facets
    assert updated.observed_revision == 4 and updated.observed_at == WHEN
    assert updated.entry.hold_id == first.entry.hold_id
    assert updated.entry.expires_at == first.entry.expires_at
    assert updated.entry.divergent_facets == ("power", "vendor_mode")
    assert holds.view().fingerprint != frozen.fingerprint
    assert frozen.entries == (first.entry,)
    assert holds.observe(replace(changed, revision=4)) is None
    assert holds.observe(replace(changed, revision=4, observed_facets=(("power", "true"),))) is None
    invalidated = holds.observation_lost(KEY, WHEN)
    assert invalidated is not None
    assert invalidated.observed_facets == changed.observed_facets
    assert invalidated.observed_revision == 4


def test_new_revision_with_same_divergent_facets_updates_only_on_value_change() -> None:
    holds = manager()
    holds.confirm(replace(target(), expected_facets=(("vendor_mode", '"bright"'),)))
    first = holds.observe(replace(edge(), observed_facets=(("vendor_mode", '"dim"'),)))
    assert first is not None
    assert (
        holds.observe(replace(edge(revision=4), observed_facets=(("vendor_mode", '"dim"'),)))
        is None
    )
    changed = holds.observe(
        replace(edge(revision=5), observed_facets=(("vendor_mode", '"medium"'),))
    )
    assert changed is not None and changed.event == "updated"
    assert changed.entry.hold_id == first.entry.hold_id
    assert changed.entry.expires_at == first.entry.expires_at
    assert changed.observed_facets == (("vendor_mode", '"medium"'),)


def test_observation_break_invalidates_and_recovery_baseline_does_not_hold() -> None:
    holds = manager()
    holds.confirm(target())
    opened = holds.observe(edge())
    assert opened is not None
    invalidated = holds.observation_lost(KEY, WHEN)
    assert invalidated is not None
    assert invalidated.event == "invalidated"
    assert invalidated.invalidation_reason == "observation_lost"
    assert fullmatch(r"[0-9a-f]{32}", invalidated.operation_id)
    assert invalidated.entry == opened.entry
    assert invalidated.target == opened.target
    assert invalidated.observed_facets == opened.observed_facets
    assert invalidated.observed_revision == opened.observed_revision
    assert invalidated.observed_at == WHEN
    assert holds.view().entries == ()
    assert holds.observe(edge(revision=4)) is None
    assert manager().view().entries == ()  # process restart has no live hold


def test_hold_lifecycle_fact_has_unknown_origin_and_exact_target_maps() -> None:
    holds = manager()
    holds.confirm(target())
    opened = holds.observe(edge())
    assert opened is not None

    class Ingress:
        fact = None

        def admit(self, fact):
            self.fact = fact
            return True

    ingress = Ingress()
    assert (
        emit_hold_transition(
            opened,
            actuators=SimpleNamespace(
                by_id={KEY[0]: SimpleNamespace(where=Location("room", room_id="lab"))}
            ),
            ingress=ingress,
            diagnostics=ProducerDiagnosticLedger(),
            correlation_id="cycle-1",
            actuator_generation_fingerprint="actuator-generation",
        )
        is True
    )
    fact = ingress.fact
    assert fact is not None
    assert fact.fact_type == "manual_hold.lifecycle"
    assert fact.how.source.kind == "analyzer"
    assert fact.value["origin"] == "unknown"
    assert fact.value["origin_evidence"] == "none"
    assert fact.value["expected_values"]["power"] == "true"
    assert fact.value["observed_values"]["power"] == "false"
    assert fact.value["expectation_reaction_ids"]["power"] == "reaction-1"
    assert fact.value["operation_id"] == holds.live_holds[0].last_operation_id
    from custom_components.heima.v3.runtime.divergence_hold import facet_fingerprint

    assert fact.value["expected_fingerprint"] == facet_fingerprint({"power": "true"})
    assert fact.value["observed_fingerprint"] == facet_fingerprint({"power": "false"})


def test_discarded_last_hold_fact_is_recorded_from_queue_admission() -> None:
    holds = manager()
    assert holds.last_operation_id(KEY) is None
    holds.confirm(target())
    opened = holds.observe(edge())
    assert opened is not None
    assert holds.last_operation_id(KEY) == opened.operation_id

    class Ingress:
        fact = None

        def admit(self, fact):
            self.fact = fact
            return True

    ingress = Ingress()
    assert emit_hold_transition(
        opened,
        actuators=SimpleNamespace(
            by_id={KEY[0]: SimpleNamespace(where=Location("room", room_id="lab"))}
        ),
        ingress=ingress,
        diagnostics=ProducerDiagnosticLedger(),
        correlation_id="cycle-1",
        actuator_generation_fingerprint="actuator-generation",
    )
    owner = SimpleNamespace(_holds=holds, _hold_audit_discards={})
    queue = FactRetryQueue(
        (LossStreamBinding("hold", "event", "manual_hold.lifecycle", ingress.fact.where),),
        capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES,
        on_discard=lambda item: ActiveCycleExecutionOwner._record_discarded_hold_fact(owner, item),
    )
    prepared = prepare_pending_fact(ingress.fact, AppendOrder(1, 1), "event")
    assert queue.admit(prepared).discarded == (AppendOrder(1, 1),)
    assert owner._hold_audit_discards == {KEY: opened.operation_id}
    assert queue.global_discarded_counts == (1, 0)
    owner._hold_audit_discards.clear()
    assert holds.observe(edge(revision=4, value="unknown")) is not None
    ActiveCycleExecutionOwner._record_discarded_hold_fact(owner, prepared)
    assert owner._hold_audit_discards == {}


@pytest.mark.parametrize(
    "error", [PayloadValidationError(PayloadErrorCode.SIZE), TypeError("shape")]
)
def test_hold_audit_construction_failure_records_bounded_diagnostic(monkeypatch, error) -> None:
    holds = manager()
    holds.confirm(target())
    opened = holds.observe(edge())
    assert opened is not None
    diagnostics = ProducerDiagnosticLedger()

    class Ingress:
        def admit(self, fact):
            pytest.fail("Construction failure must not admit a fact")

    def fail_build(**kwargs):
        raise error

    monkeypatch.setattr(divergence_hold_event, "build_house_fact", fail_build)
    assert (
        emit_hold_transition(
            opened,
            actuators=SimpleNamespace(
                by_id={KEY[0]: SimpleNamespace(where=Location("room", room_id="lab"))}
            ),
            ingress=Ingress(),
            diagnostics=diagnostics,
            correlation_id="cycle-1",
            actuator_generation_fingerprint="actuator-generation",
        )
        is False
    )
    entry = diagnostics.snapshot()[("layer0.divergence_hold", "hold_audit_construction_failed")]
    assert (entry.offending_ref, entry.last_at, entry.count) == (opened.entry.hold_id, WHEN, 1)


def test_hold_audit_admission_false_adds_no_diagnostic() -> None:
    holds = manager()
    holds.confirm(target())
    opened = holds.observe(edge())
    assert opened is not None
    diagnostics = ProducerDiagnosticLedger()

    class Ingress:
        def admit(self, fact):
            return False

    assert (
        emit_hold_transition(
            opened,
            actuators=SimpleNamespace(
                by_id={KEY[0]: SimpleNamespace(where=Location("room", room_id="lab"))}
            ),
            ingress=Ingress(),
            diagnostics=diagnostics,
            correlation_id="cycle-1",
            actuator_generation_fingerprint="actuator-generation",
        )
        is False
    )
    assert not diagnostics.snapshot()


@pytest.mark.parametrize(
    ("origin", "proof", "manual_actor"),
    [
        ("external_automation", "automation_execution", None),
        ("external_integration", "integration_link", None),
        ("manual", "approved_physical_control", "physical"),
        ("manual", "direct_authenticated_command", "resident"),
    ],
)
def test_hold_lifecycle_keeps_verified_edge_origin(origin, proof, manual_actor) -> None:
    holds = manager()
    holds.confirm(target())
    opened = holds.observe(edge(origin=origin, proof=proof), manual_actor=manual_actor)
    assert opened is not None

    class Ingress:
        fact = None

        def admit(self, fact):
            self.fact = fact
            return True

    ingress = Ingress()
    assert (
        emit_hold_transition(
            opened,
            actuators=SimpleNamespace(
                by_id={KEY[0]: SimpleNamespace(where=Location("room", room_id="lab"))}
            ),
            ingress=ingress,
            diagnostics=ProducerDiagnosticLedger(),
            correlation_id="cycle-1",
            actuator_generation_fingerprint="actuator-generation",
        )
        is True
    )
    assert ingress.fact is not None
    assert (ingress.fact.value["origin"], ingress.fact.value["origin_evidence"]) == (
        origin,
        proof,
    )
    assert ingress.fact.value["manual_actor"] == manual_actor


def test_hold_expiry_keeps_the_last_edge_origin_without_guessing_an_actor() -> None:
    holds = manager()
    holds.confirm(target())
    first = holds.observe(edge(origin="external_automation", proof="automation_execution"))
    assert first is not None
    expired = holds.expire(KEY, first.entry.hold_id, WHEN)
    assert expired is not None
    assert (expired.origin, expired.origin_proof, expired.manual_actor) == (
        "external_automation",
        "automation_execution",
        None,
    )


def test_confirmed_target_needs_registered_channel_and_canonical_facets() -> None:
    with pytest.raises(ValueError, match="canonical expected facets"):
        ConfirmedChannelTarget(
            *KEY,
            "reaction-1",
            "generation",
            "activation",
            "fingerprint",
            (("power", "true"), ("power", "false")),
            "epoch",
            0,
            Window(1),
        )
    with pytest.raises(ValueError, match="registered channel"):
        manager().confirm(
            ConfirmedChannelTarget(
                "other",
                "on_off",
                "reaction-1",
                "generation",
                "activation",
                "fingerprint",
                (("power", "true"),),
                "epoch",
                0,
                Window(1),
            )
        )


@settings(max_examples=25, deadline=None)
@given(st.floats(min_value=0.001, max_value=3600, allow_nan=False))
def test_expiry_never_uses_an_obsolete_hold_id(duration: float) -> None:
    holds = manager()
    holds.confirm(target(duration=duration))
    first = holds.observe(edge())
    assert first is not None
    expired = holds.expire(KEY, first.entry.hold_id, first.entry.expires_at)
    assert expired is not None and expired.event == "expired"
    assert fullmatch(r"[0-9a-f]{32}", expired.operation_id)
    assert expired.entry == first.entry and expired.target == first.target
    assert expired.observed_facets == first.observed_facets
    assert expired.observed_revision == first.observed_revision
    assert expired.observed_at == first.entry.expires_at
    assert holds.expire(KEY, first.entry.hold_id, first.entry.expires_at) is None
    assert holds.view().entries == ()


def test_update_and_convergence_carry_each_edge_origin_and_expiry_keeps_the_last() -> None:
    """Every transition reports its own edge's verified origin; expiry reuses the latest."""
    holds = manager()
    holds.confirm(replace(target(), expected_facets=(("vendor_mode", '"bright"'),)))

    def mode(revision: int, value: str, origin: str, proof: str):
        return replace(
            edge(revision=revision, origin=origin, proof=proof),
            observed_facets=(("vendor_mode", value),),
        )

    opened = holds.observe(
        mode(3, '"dim"', "manual", "direct_authenticated_command"), manual_actor="administrator"
    )
    assert opened is not None
    expired = holds.expire(KEY, opened.entry.hold_id, WHEN)
    assert expired is not None and expired.manual_actor == "administrator"

    holds.confirm(replace(target(revision=4), expected_facets=(("vendor_mode", '"bright"'),)))
    holds.observe(mode(5, '"dim"', "external_automation", "automation_execution"))
    updated = holds.observe(
        mode(6, '"medium"', "manual", "direct_authenticated_command"), manual_actor="resident"
    )
    assert updated is not None and updated.event == "updated"
    assert (updated.origin, updated.origin_proof, updated.manual_actor) == (
        "manual",
        "direct_authenticated_command",
        "resident",
    )
    expired = holds.expire(KEY, updated.entry.hold_id, WHEN)
    assert expired is not None
    assert (expired.origin, expired.origin_proof, expired.manual_actor) == (
        "manual",
        "direct_authenticated_command",
        "resident",
    )

    holds.confirm(replace(target(revision=7), expected_facets=(("vendor_mode", '"bright"'),)))
    holds.observe(mode(8, '"dim"', "external_automation", "automation_execution"))
    converged = holds.observe(
        mode(9, '"bright"', "manual", "approved_physical_control"), manual_actor="physical"
    )
    assert converged is not None and converged.event == "converged"
    assert (converged.origin, converged.origin_proof, converged.manual_actor) == (
        "manual",
        "approved_physical_control",
        "physical",
    )
