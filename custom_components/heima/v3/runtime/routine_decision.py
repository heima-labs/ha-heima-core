"""Frozen Initial-V3 routine trigger and guard evaluation."""

import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from functools import partial
from hashlib import sha256
from types import MappingProxyType
from typing import Literal, cast

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.cycle_barrier import CycleInputBarrier
from ..contracts.fact_state import FactIdentityKey, state_identity_key
from ..contracts.house_facts import HouseFact
from ..contracts.instants import EvidenceInstant
from ..contracts.location import Location
from ..contracts.recovery_view import FrozenRecoveryView
from ..contracts.timing import LearnedWindow, Window
from ..storage.sqlite_composed_generation import StagedLayerRecord
from .divergence_hold import HoldAdmissionView
from .frozen_calendar_view import FrozenCalendarView
from .frozen_history_view import FrozenHistoryView
from .light_state_translation import compiled_light_variant
from .reaction_authority import FrozenReactionAuthorityView, ReactionMode
from .reaction_guard_capabilities import (
    OCCUPANCY_PASS_VALUE,
    ambient_dark_key,
    ambient_dark_passes,
    opening_security_passes,
    quiet_hours_key,
    quiet_hours_passes,
    weather_key,
    weather_passes,
)

type RoutineOutcome = Literal["not_triggered", "guards_unsatisfied", "abstained", "eligible"]


@dataclass(frozen=True, slots=True)
class StateTransitionInput:
    claim_key: FactIdentityKey
    previous: HouseFact | None
    current: HouseFact


@dataclass(frozen=True, slots=True)
class CommandLease:
    actuator_id: str
    controlled_channel: str
    reaction_id: str
    configuration_generation_id: str
    reaction_activation_id: str
    snapshot_id: str


@dataclass(frozen=True, slots=True)
class CommandOwnershipView:
    leases: tuple[CommandLease, ...]
    layer2_generation_fingerprint: str
    fingerprint: str


def freeze_command_ownership_view(
    layer2_fingerprint: str, leases: tuple[CommandLease, ...]
) -> CommandOwnershipView:
    ordered = tuple(sorted(leases, key=lambda item: (item.actuator_id, item.controlled_channel)))
    return CommandOwnershipView(
        ordered,
        layer2_fingerprint,
        sha256(canonical_json_bytes((ordered, layer2_fingerprint))).hexdigest(),
    )


@dataclass(frozen=True, slots=True)
class DecisionSnapshot:
    snapshot_id: str
    cycle_id: int
    when: EvidenceInstant
    input_barrier: CycleInputBarrier
    layer2_generation_fingerprint: str
    semantic_generation_fingerprint: str
    input_fact_group: tuple[HouseFact, ...]
    current_layer2_facts: Mapping[FactIdentityKey, HouseFact]
    semantic_claims: Mapping[FactIdentityKey, HouseFact]
    semantic_episodes: tuple[HouseFact, ...]
    state_transition_inputs: tuple[StateTransitionInput, ...]
    history_view: FrozenHistoryView
    calendar_view: FrozenCalendarView
    hold_admission_view: HoldAdmissionView
    command_ownership_view: CommandOwnershipView
    recovery_view: FrozenRecoveryView
    reaction_authority_view: FrozenReactionAuthorityView


def freeze_decision_snapshot(
    *,
    barrier: CycleInputBarrier,
    layer2_fingerprint: str,
    semantic_fingerprint: str,
    input_fact_group: tuple[HouseFact, ...],
    current_layer2_facts: Mapping[FactIdentityKey, HouseFact],
    semantic_claims: Mapping[FactIdentityKey, HouseFact],
    semantic_episodes: tuple[HouseFact, ...],
    state_transition_inputs: tuple[StateTransitionInput, ...],
    history_view: FrozenHistoryView,
    calendar_view: FrozenCalendarView,
    hold_admission_view: HoldAdmissionView,
    command_ownership_view: CommandOwnershipView,
    recovery_view: FrozenRecoveryView,
    reaction_authority_view: FrozenReactionAuthorityView,
) -> DecisionSnapshot:
    """Detach all mutable maps at the completed Layer-2/Layer-4 barrier."""
    inputs = tuple(sorted(state_transition_inputs, key=lambda item: item.claim_key.fact_type))
    digest = sha256(
        canonical_json_bytes(
            (
                barrier.cycle_id,
                barrier.when,
                barrier,
                layer2_fingerprint,
                semantic_fingerprint,
                calendar_view.fingerprint,
                hold_admission_view.fingerprint,
                command_ownership_view.fingerprint,
                recovery_view.fingerprint,
                reaction_authority_view.fingerprint,
                inputs,
            )
        )
    ).hexdigest()
    return DecisionSnapshot(
        digest,
        barrier.cycle_id,
        barrier.when,
        barrier,
        layer2_fingerprint,
        semantic_fingerprint,
        tuple(input_fact_group),
        MappingProxyType(dict(current_layer2_facts)),
        MappingProxyType(dict(semantic_claims)),
        tuple(semantic_episodes),
        inputs,
        history_view,
        calendar_view,
        hold_admission_view,
        command_ownership_view,
        recovery_view,
        reaction_authority_view,
    )


@dataclass(frozen=True, slots=True)
class RoutineMember:
    actuator_id: str
    controlled_channel: str
    power: bool
    action_intent: str = "light_state"
    semantic_variant_id: str = "default"


@dataclass(frozen=True, slots=True)
class ActionGuard:
    capability_id: str
    key: FactIdentityKey
    passes: Callable[[HouseFact | None], bool] | None
    alarm_key: FactIdentityKey | None = None
    semantic_first: bool = False


@dataclass(frozen=True, slots=True)
class RoutinePlan:
    reaction_id: str
    descriptor_id: str
    descriptor_version: str
    subject: Location
    trigger_from: str
    trigger_to: str
    guard_where: Location | None
    members: tuple[RoutineMember, ...]
    plan_fingerprint: str
    delay_window: LearnedWindow | None = None
    delay_permission_id: str | None = None
    action_guards: tuple[ActionGuard, ...] = ()

    @property
    def trigger_key(self) -> FactIdentityKey:
        return state_identity_key("occupancy", self.subject)

    @property
    def guard_key(self) -> FactIdentityKey | None:
        return (
            state_identity_key("occupancy", self.guard_where)
            if self.guard_where is not None
            else None
        )


def load_routine_plans(layer5: StagedLayerRecord) -> tuple[RoutinePlan, ...]:
    """Decode the already restaged, committed core archive into typed plans."""
    archive = json.loads(layer5.definition_bytes)
    plans = []
    for definition in archive.get("definitions", ()):
        config = definition["configuration"]
        subject = config["subject"]
        trigger = config["trigger"]
        guard = next(
            item["definition"]
            for item in archive["guard_profiles"]
            if item["guard_profile_id"] == config["guard_profile_id"]
        )
        bindings = {item["capability_id"]: item for item in guard["bindings"]}
        binding = bindings.get("occupancy")
        members = tuple(
            RoutineMember(
                item["member"]["actuator_id"],
                item["member"]["controlled_channel"],
                item["target"]["power"],
                item["member"]["action_intent"],
                compiled_light_variant(item),
            )
            for item in definition["compiled_bundle"]
        )
        delay_window = (
            LearnedWindow(
                Window(config["seed_delay_seconds"]),
                "occupancy",
                Location(subject["scope"], room_id=subject["room_id"]),
                Window(config["minimum_delay_seconds"]),
                Window(config["maximum_delay_seconds"]),
            )
            if config["timing_path_id"] == "room_vacancy_return_delay"
            else None
        )
        plans.append(
            RoutinePlan(
                definition["reaction_id"],
                config["reaction_descriptor_id"],
                config["reaction_descriptor_version"],
                Location(subject["scope"], room_id=subject["room_id"]),
                trigger["from_value"],
                trigger["to_value"],
                Location(binding["where"]["scope"], room_id=binding["where"]["room_id"])
                if binding is not None
                else None,
                members,
                definition["plan_fingerprint"],
                delay_window,
                definition["compiled_bundle"][0]["delay_permission_id"]
                if delay_window is not None
                else None,
                tuple(
                    sorted(
                        (
                            tuple(
                                ActionGuard(capability_id, key(bindings[capability_id]), passes)
                                for capability_id, key, passes in (
                                    (
                                        "ambient_dark",
                                        ambient_dark_key,
                                        ambient_dark_passes,
                                    ),
                                    (
                                        "quiet_hours.v1",
                                        quiet_hours_key,
                                        quiet_hours_passes,
                                    ),
                                )
                                if capability_id in bindings
                            )
                            + (
                                (
                                    ActionGuard(
                                        "opening_security",
                                        state_identity_key("occupancy", Location("casa")),
                                        None,
                                        state_identity_key("security.alarm_mode", Location("casa"))
                                        if bindings["opening_security"]["alarm_mode"] is not None
                                        else None,
                                        True,
                                    ),
                                )
                                if "opening_security" in bindings
                                else ()
                            )
                            + tuple(
                                ActionGuard(
                                    capability_id,
                                    weather_key(bindings[capability_id]),
                                    partial(
                                        weather_passes,
                                        limit=cast(float, bindings[capability_id]["limit"])
                                        if bindings[capability_id]["kind"] == "reading"
                                        else None,
                                    ),
                                )
                                for capability_id in ("precipitation", "wind")
                                if capability_id in bindings
                            )
                        ),
                        key=lambda guard: guard.capability_id,
                    )
                ),
            )
        )
    return tuple(sorted(plans, key=lambda plan: plan.reaction_id))


@dataclass(frozen=True, slots=True)
class RoutineEvaluation:
    plan: RoutinePlan
    configuration_generation_id: str
    mode: ReactionMode
    snapshot_id: str
    outcome: RoutineOutcome
    evaluation_reason_codes: tuple[str, ...]
    suppression_reason_codes: tuple[str, ...]
    failed_guard_capabilities: tuple[str, ...]
    triggered: bool


def evaluate_routine(
    plan: RoutinePlan,
    snapshot: DecisionSnapshot,
    *,
    delayed_ready: bool = False,
    continuation: bool = False,
) -> RoutineEvaluation:
    """Read only the declared transition pair, casa guard and frozen authority."""
    authority = next(
        (
            entry
            for entry in snapshot.reaction_authority_view.active_modes
            if entry[0] == plan.reaction_id
        ),
        None,
    )
    if authority is None:
        raise ValueError("Configured Reaction has no authority projection")
    _, generation_id, mode = authority
    if plan.delay_window is not None:
        current = snapshot.semantic_claims.get(plan.trigger_key)
        if current is None or not current.how.available:
            trigger = "missing"
        elif delayed_ready and current.value == "absent":
            trigger = "matched"
        else:
            trigger = "unmatched"
    elif continuation:
        current = snapshot.semantic_claims.get(plan.trigger_key)
        if current is None or not current.how.available:
            trigger = "missing"
        elif current.value == plan.trigger_to:
            trigger = "matched"
        else:
            trigger = "unmatched"
    else:
        pair = next(
            (
                item
                for item in snapshot.state_transition_inputs
                if item.claim_key == plan.trigger_key
            ),
            None,
        )
        if (
            pair is None
            or pair.previous is None
            or not pair.previous.how.available
            or not pair.current.how.available
            or pair.previous.how.source.configuration_fingerprint
            != pair.current.how.source.configuration_fingerprint
            or pair.previous.how.source.route_fingerprint
            != pair.current.how.source.route_fingerprint
        ):
            trigger = "missing"
        elif pair.previous.value != plan.trigger_from or pair.current.value != plan.trigger_to:
            trigger = "unmatched"
        else:
            trigger = "matched"
    if trigger == "missing":
        outcome: RoutineOutcome = "abstained"
        reasons: tuple[str, ...] = ()
        suppressions: tuple[str, ...] = ("missing_required_input",)
        failed: tuple[str, ...] = ()
    elif trigger == "unmatched":
        outcome, reasons, suppressions, failed = (
            "not_triggered",
            ("trigger_not_matched",),
            (),
            (),
        )
    else:
        guard = snapshot.semantic_claims.get(plan.guard_key) if plan.guard_key is not None else None
        if plan.guard_key is None:
            outcome, reasons, suppressions, failed = "eligible", (), (), ()
        elif guard is None or not guard.how.available:
            outcome, reasons, suppressions, failed = (
                "abstained",
                (),
                ("missing_required_input",),
                (),
            )
        elif guard.value != OCCUPANCY_PASS_VALUE:
            outcome, reasons, suppressions, failed = (
                "guards_unsatisfied",
                ("semantic_guard_unsatisfied",),
                (),
                ("occupancy",),
            )
        else:
            outcome, reasons, suppressions, failed = "eligible", (), (), ()
    return RoutineEvaluation(
        plan,
        generation_id,
        mode,
        snapshot.snapshot_id,
        outcome,
        reasons,
        suppressions,
        failed,
        trigger == "matched",
    )


def failed_action_guards(plan: RoutinePlan, snapshot: DecisionSnapshot) -> tuple[str, ...]:
    """Evaluate every bound action guard on the frozen snapshot, at admission only."""
    return tuple(
        guard.capability_id
        for guard in plan.action_guards
        if not (
            opening_security_passes(
                snapshot.semantic_claims.get(guard.key),
                snapshot.current_layer2_facts.get(guard.alarm_key)
                if guard.alarm_key is not None
                else None,
                alarm_bound=guard.alarm_key is not None,
            )
            if guard.semantic_first
            else guard.passes is not None
            and guard.passes(snapshot.current_layer2_facts.get(guard.key))
        )
    )
