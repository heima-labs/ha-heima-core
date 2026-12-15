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


def _passes_single_guard_input(
    facts: tuple[HouseFact | None, ...], evaluator: Callable[[HouseFact | None], bool]
) -> bool:
    return evaluator(facts[0])


def _passes_weather_guard_input(facts: tuple[HouseFact | None, ...], limit: float | None) -> bool:
    return weather_passes(facts[0], limit=limit)


def _build_action_guards(bindings: Mapping[str, Mapping[str, object]]) -> tuple[ActionGuard, ...]:
    guards = []
    for capability_id, key, evaluator in (
        ("ambient_dark", ambient_dark_key, ambient_dark_passes),
        ("quiet_hours.v1", quiet_hours_key, quiet_hours_passes),
    ):
        if capability_id in bindings:
            guards.append(
                ActionGuard(
                    capability_id,
                    (ActionGuardInput("layer2", key(bindings[capability_id])),),
                    partial(_passes_single_guard_input, evaluator=evaluator),
                )
            )
    if "opening_security" in bindings:
        alarm_bound = bindings["opening_security"]["alarm_mode"] is not None
        inputs: tuple[ActionGuardInput, ...] = (
            ActionGuardInput("semantic", state_identity_key("occupancy", Location("casa"))),
        )
        if alarm_bound:
            inputs += (
                ActionGuardInput(
                    "layer2", state_identity_key("security.alarm_mode", Location("casa"))
                ),
            )
        guards.append(
            ActionGuard(
                "opening_security",
                inputs,
                lambda facts: opening_security_passes(
                    facts[0], facts[1] if alarm_bound else None, alarm_bound=alarm_bound
                ),
            )
        )
    for capability_id in ("precipitation", "wind"):
        if capability_id in bindings:
            binding = bindings[capability_id]
            limit = cast(float, binding["limit"]) if binding["kind"] == "reading" else None
            guards.append(
                ActionGuard(
                    capability_id,
                    (ActionGuardInput("layer2", weather_key(binding)),),
                    partial(_passes_weather_guard_input, limit=limit),
                )
            )
    return tuple(sorted(guards, key=lambda guard: guard.capability_id))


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
class ActionGuardInput:
    source: Literal["layer2", "semantic"]
    key: FactIdentityKey


@dataclass(frozen=True, slots=True)
class ActionGuard:
    capability_id: str
    inputs: tuple[ActionGuardInput, ...]
    passes: Callable[[tuple[HouseFact | None, ...]], bool]


@dataclass(frozen=True, slots=True)
class OptionalDirectAxis:
    slot_id: str
    key: FactIdentityKey
    selected_bucket: bool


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
    optional_direct_axes: tuple[OptionalDirectAxis, ...] = ()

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
                _build_action_guards(bindings),
                tuple(
                    OptionalDirectAxis(
                        axis["slot_id"],
                        state_identity_key(
                            "quiet_hours.active"
                            if axis["slot_id"] == "quiet_hours"
                            else "privacy.active",
                            Location("casa")
                            if axis["slot_id"] == "quiet_hours"
                            else Location(subject["scope"], room_id=subject["room_id"]),
                        ),
                        config["canonical_envelope"]["supported_cells"][0]["axis_values"][index][
                            "value"
                        ],
                    )
                    for index, axis in enumerate(config["canonical_envelope"]["axes"])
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
        axis_facts = tuple(
            snapshot.current_layer2_facts.get(axis.key) for axis in plan.optional_direct_axes
        )
        if any(fact is None or not fact.how.available for fact in axis_facts):
            outcome, reasons, suppressions, failed = (
                "abstained",
                (),
                ("missing_required_input",),
                (),
            )
        elif any(
            fact.value is not axis.selected_bucket
            for axis, fact in zip(
                plan.optional_direct_axes, cast(tuple[HouseFact, ...], axis_facts)
            )
        ):
            outcome, reasons, suppressions, failed = (
                "guards_unsatisfied",
                ("scenario_not_selected",),
                (),
                (),
            )
        else:
            outcome, reasons, suppressions, failed = _semantic_guard_result(plan, snapshot)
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


def _semantic_guard_result(
    plan: RoutinePlan, snapshot: DecisionSnapshot
) -> tuple[RoutineOutcome, tuple[str, ...], tuple[str, ...], tuple[str, ...]]:
    outcome: RoutineOutcome
    reasons: tuple[str, ...]
    suppressions: tuple[str, ...]
    failed: tuple[str, ...]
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
    return outcome, reasons, suppressions, failed


def action_guard_facts(
    guard: ActionGuard, snapshot: DecisionSnapshot
) -> tuple[HouseFact | None, ...]:
    return tuple(
        (
            snapshot.current_layer2_facts if item.source == "layer2" else snapshot.semantic_claims
        ).get(item.key)
        for item in guard.inputs
    )


def failed_action_guards(plan: RoutinePlan, snapshot: DecisionSnapshot) -> tuple[str, ...]:
    """Evaluate every bound action guard on the frozen snapshot, at admission only."""
    return tuple(
        guard.capability_id
        for guard in plan.action_guards
        if not guard.passes(action_guard_facts(guard, snapshot))
    )
