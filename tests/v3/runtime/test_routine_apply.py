"""Physical ApplyStep confirmation requires a newer coherent channel edge."""

import pytest

from custom_components.heima.v3.contracts.timing import Window
from custom_components.heima.v3.runtime.actuator_observation_edge import (
    ChannelObservationSnapshot,
    NormalizedActuatorObservationEdge,
)
from custom_components.heima.v3.runtime.routine_apply import (
    RoutineApplyOwner,
    prepare_routine_step,
)
from custom_components.heima.v3.runtime.routine_decision import (
    CommandLease,
    freeze_command_ownership_view,
)


def step():
    return prepare_routine_step(
        actuator_id="lamp",
        controlled_channel="on_off",
        entity_id="light.lamp",
        expected_power=True,
        reaction_id="routine",
        configuration_generation_id="gen",
        reaction_activation_id="activation",
        snapshot_id="snapshot-1",
        hold_duration=Window(30),
        observation=ChannelObservationSnapshot("epoch", 2, (("power", "false"),)),
        actuation_adapter_id="ha_light_v1",
    )


def edge(*, epoch="epoch", revision=3, power="true"):
    return NormalizedActuatorObservationEdge(
        "lamp",
        "on_off",
        "edge",
        epoch,
        revision,
        (("power", power),),
        ("power",),
        "2026-10-31T10:00:00+00:00",
        "unknown",
        "none",
    )


@pytest.mark.parametrize(
    ("epoch", "revision", "power", "confirmed"),
    [
        ("epoch", 2, "true", False),
        ("epoch", 3, "false", False),
        ("other", 3, "true", False),
        ("epoch", 3, "true", True),
    ],
)
def test_pending_decision_table(epoch, revision, power, confirmed):
    owner = RoutineApplyOwner()
    prepared = step()
    owner.start(prepared, None)
    owner.mark_call_outcome(prepared.key, True)
    consumed, confirmed_step, _ = owner.observe(edge(epoch=epoch, revision=revision, power=power))
    assert consumed
    assert (confirmed_step is not None) is confirmed
    if confirmed:
        assert not owner.has_pending(("lamp", "on_off"))
        assert [
            (
                item.step,
                item.physical_outcome,
                item.reason,
                item.observation_revision,
                item.call_outcome,
            )
            for item in owner.take_outcomes()
        ] == [(prepared, "fully_confirmed", None, revision, "completed")]
    elif epoch == "other":
        assert [
            (
                item.step,
                item.physical_outcome,
                item.reason,
                item.observation_revision,
                item.call_outcome,
            )
            for item in owner.take_outcomes()
        ] == [(prepared, "unconfirmed", "observation_unavailable", None, "completed")]
    else:
        assert owner.take_outcomes() == ()


def test_timeout_retains_target_for_late_match_but_break_clears_it():
    owner = RoutineApplyOwner()
    prepared = step()
    owner.start(prepared, None)
    owner.mark_call_outcome(prepared.key, True)
    assert owner.expire(prepared.key, "stale") is None
    assert owner.has_pending(prepared.key)
    assert owner.expire(prepared.key, prepared.apply_step_id) is not None
    assert [
        (item.step, item.physical_outcome, item.reason, item.call_outcome)
        for item in owner.take_outcomes()
    ] == [(prepared, "unconfirmed", "observation_timeout", "completed")]
    consumed, late, _ = owner.observe(edge(power="false"))
    assert not consumed and late is None
    consumed, late, _ = owner.observe(edge(revision=2))
    assert not consumed and late is None
    consumed, late, _ = owner.observe(edge(revision=4))
    assert consumed and late == prepared
    owner.start(prepared, None)
    assert owner.observation_lost(prepared.key) is not None
    assert [item.reason for item in owner.take_outcomes()] == ["observation_unavailable"]
    assert owner.observe(edge())[0] is False


def test_late_confirmation_requires_same_epoch_and_does_not_replace_timeout_outcome():
    owner = RoutineApplyOwner()
    prepared = step()
    owner.start(prepared, None)
    owner.expire(prepared.key, prepared.apply_step_id)
    original = owner.take_outcomes()
    consumed, late, _ = owner.observe(edge(epoch="other"))
    assert not consumed and late is None
    assert owner.timed_out_steps() == ()
    assert owner.take_outcomes() == ()
    assert original[0].physical_outcome == "unconfirmed"


def test_authority_revocation_retires_pending_confirmation_once():
    owner = RoutineApplyOwner()
    prepared = step()
    owner.start(prepared, None)
    owner.mark_call_outcome(prepared.key, False)
    revoked = owner.revoke(prepared.key)
    assert revoked is not None and revoked.step == prepared
    assert not owner.has_pending(prepared.key)
    assert owner.revoke(prepared.key) is None
    assert [
        (
            item.step,
            item.physical_outcome,
            item.reason,
            item.observation_revision,
            item.call_outcome,
        )
        for item in owner.take_outcomes()
    ] == [(prepared, "unconfirmed", "authority_revoked", None, "failed")]
    assert owner.take_outcomes() == ()


def test_revoking_a_timed_out_target_keeps_its_original_terminal_outcome():
    owner = RoutineApplyOwner()
    prepared = step()
    owner.start(prepared, None)
    assert owner.expire(prepared.key, prepared.apply_step_id) is not None
    assert [item.reason for item in owner.take_outcomes()] == ["observation_timeout"]
    assert owner.revoke(prepared.key) is not None
    assert owner.timed_out_steps() == ()
    assert owner.take_outcomes() == ()


def test_frozen_command_ownership_identifies_the_pending_activation():
    prepared = step()
    lease = CommandLease(
        prepared.actuator_id,
        prepared.controlled_channel,
        prepared.reaction_id,
        prepared.configuration_generation_id,
        prepared.reaction_activation_id,
        prepared.snapshot_id,
    )
    empty = freeze_command_ownership_view("layer2", ())
    owned = freeze_command_ownership_view("layer2", (lease,))
    assert owned.leases == (lease,)
    assert owned.fingerprint != empty.fingerprint


def test_expected_facets_match_only_unresolved_pending_targets():
    """A timed-out target cannot claim an unrelated later edge as Heima's."""
    owner = RoutineApplyOwner()
    prepared = step()
    on, off = (("power", "true"),), (("power", "false"),)
    assert not owner.expects(prepared.key, on)
    owner.start(prepared, None)
    assert owner.expects(prepared.key, on)
    assert not owner.expects(prepared.key, off)
    assert not owner.expects(("lamp", "other"), on)
    owner.expire(prepared.key, prepared.apply_step_id)
    assert not owner.expects(prepared.key, on)
    owner.observe(edge(revision=4))
    assert not owner.expects(prepared.key, on)
