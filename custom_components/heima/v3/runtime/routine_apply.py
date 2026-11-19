"""Process-local physical confirmation for one admitted core-light ApplyStep."""

from dataclasses import dataclass, replace
from hashlib import sha256
from typing import Literal

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.timing import Window
from .actuator_observation_edge import (
    ChannelObservationSnapshot,
    NormalizedActuatorObservationEdge,
)
from .divergence_hold import ConfirmedChannelTarget
from .light_state_translation import translate_light_state

type ApplyKey = tuple[str, str]
type ApplyAdmission = Literal["blocked", "already_satisfied", "dispatch"]
LIGHT_CONFIRMATION_WINDOW = Window(10)


@dataclass(frozen=True, slots=True)
class RoutineApplyStep:
    apply_step_id: str
    actuator_id: str
    controlled_channel: str
    entity_id: str
    expected_power: bool
    reaction_id: str
    configuration_generation_id: str
    reaction_activation_id: str
    snapshot_id: str
    target_fingerprint: str
    hold_duration: Window
    observation: ChannelObservationSnapshot
    service: str

    @property
    def key(self) -> ApplyKey:
        return self.actuator_id, self.controlled_channel

    @property
    def expected_facets(self) -> tuple[tuple[str, str], ...]:
        return (("power", "true" if self.expected_power else "false"),)


def prepare_routine_step(
    *,
    actuator_id: str,
    controlled_channel: str,
    entity_id: str,
    expected_power: bool,
    reaction_id: str,
    configuration_generation_id: str,
    reaction_activation_id: str,
    snapshot_id: str,
    hold_duration: Window,
    observation: ChannelObservationSnapshot,
    actuation_adapter_id: str = "ha_light_v1",
) -> RoutineApplyStep:
    service = translate_light_state(
        "light_state", "light", actuation_adapter_id, expected_power
    ).service
    target_fingerprint = sha256(
        canonical_json_bytes(("light_state_target_v1", expected_power))
    ).hexdigest()
    apply_step_id = sha256(
        canonical_json_bytes(
            (
                reaction_id,
                configuration_generation_id,
                reaction_activation_id,
                actuator_id,
                controlled_channel,
                target_fingerprint,
            )
        )
    ).hexdigest()
    return RoutineApplyStep(
        apply_step_id,
        actuator_id,
        controlled_channel,
        entity_id,
        expected_power,
        reaction_id,
        configuration_generation_id,
        reaction_activation_id,
        snapshot_id,
        target_fingerprint,
        hold_duration,
        observation,
        service,
    )


# CA4-171 self-check of one completed Heima call; `not_observed` occurs once per process.
type HeimaCallCheck = Literal["observed", "not_observed", "unchecked"]


@dataclass(frozen=True, slots=True)
class PendingApply:
    step: RoutineApplyStep
    context_id: str | None
    call_outcome: Literal["completed", "failed"] | None = None


@dataclass(frozen=True, slots=True)
class ApplyTerminalOutcome:
    step: RoutineApplyStep
    physical_outcome: Literal["fully_confirmed", "unconfirmed"]
    reason: Literal["observation_timeout", "observation_unavailable", "authority_revoked"] | None
    observation_revision: int | None
    call_outcome: Literal["completed", "failed"] | None


class RoutineApplyOwner:
    """One unresolved physical lease per channel in this process generation."""

    def __init__(self) -> None:
        self._pending: dict[ApplyKey, PendingApply] = {}
        self._timed_out: dict[ApplyKey, PendingApply] = {}
        self._outcomes: list[ApplyTerminalOutcome] = []

    def take_outcomes(self) -> tuple[ApplyTerminalOutcome, ...]:
        outcomes = tuple(self._outcomes)
        self._outcomes.clear()
        return outcomes

    def mark_call_outcome(self, key: ApplyKey, completed: bool) -> None:
        pending = self._pending.get(key)
        if pending is not None:
            self._pending[key] = replace(
                pending, call_outcome="completed" if completed else "failed"
            )

    def has_pending(self, key: ApplyKey) -> bool:
        return key in self._pending

    def expects(self, key: ApplyKey, facets: tuple[tuple[str, str], ...]) -> bool:
        """Layer 0 §5.1.1 rule 1: only an unresolved Heima target can match."""
        pending = self._pending.get(key)
        return pending is not None and pending.step.expected_facets == facets

    def pending_steps(self) -> tuple[RoutineApplyStep, ...]:
        return tuple(self._pending[key].step for key in sorted(self._pending))

    def timed_out_steps(self) -> tuple[RoutineApplyStep, ...]:
        return tuple(self._timed_out[key].step for key in sorted(self._timed_out))

    def cancel(self, key: ApplyKey) -> PendingApply | None:
        pending = self._pending.pop(key, None)
        late = self._timed_out.pop(key, None)
        return pending if pending is not None else late

    def start(self, step: RoutineApplyStep, context_id: str | None) -> None:
        if step.key in self._pending:
            raise ValueError("Channel already has an unresolved ApplyStep")
        self._timed_out.pop(step.key, None)
        self._pending[step.key] = PendingApply(step, context_id)

    def observe(
        self, edge: NormalizedActuatorObservationEdge
    ) -> tuple[bool, RoutineApplyStep | None, str | None]:
        """Consume pending edges; only a newer coherent match confirms."""
        key = edge.actuator_id, edge.controlled_channel
        pending = self._pending.get(key)
        if pending is None:
            late = self._timed_out.get(key)
            if late is None:
                return False, None, None
            step = late.step
            if edge.epoch_id != step.observation.epoch_id:
                self._timed_out.pop(key)
                return False, None, None
            if (
                edge.revision > step.observation.revision
                and edge.observed_facets == step.expected_facets
            ):
                self._timed_out.pop(key)
                return True, step, step.apply_step_id
            return False, None, None
        step = pending.step
        if edge.epoch_id != step.observation.epoch_id:
            self._pending.pop(key)
            self._outcomes.append(
                ApplyTerminalOutcome(
                    step, "unconfirmed", "observation_unavailable", None, pending.call_outcome
                )
            )
            return True, None, step.apply_step_id
        if edge.revision <= step.observation.revision:
            return True, None, None
        if edge.observed_facets != step.expected_facets:
            return True, None, None
        self._pending.pop(key)
        self._outcomes.append(
            ApplyTerminalOutcome(step, "fully_confirmed", None, edge.revision, pending.call_outcome)
        )
        return True, step, step.apply_step_id

    def observation_lost(self, key: ApplyKey) -> PendingApply | None:
        was_pending = key in self._pending
        pending = self.cancel(key)
        if pending is not None and was_pending:
            self._outcomes.append(
                ApplyTerminalOutcome(
                    pending.step,
                    "unconfirmed",
                    "observation_unavailable",
                    None,
                    pending.call_outcome,
                )
            )
        return pending

    def revoke(self, key: ApplyKey) -> PendingApply | None:
        was_pending = key in self._pending
        pending = self.cancel(key)
        if pending is not None and was_pending:
            self._outcomes.append(
                ApplyTerminalOutcome(
                    pending.step,
                    "unconfirmed",
                    "authority_revoked",
                    None,
                    pending.call_outcome,
                )
            )
        return pending

    def expire(self, key: ApplyKey, apply_step_id: str) -> PendingApply | None:
        pending = self._pending.get(key)
        if pending is None or pending.step.apply_step_id != apply_step_id:
            return None
        self._timed_out[key] = pending
        self._outcomes.append(
            ApplyTerminalOutcome(
                pending.step,
                "unconfirmed",
                "observation_timeout",
                None,
                pending.call_outcome,
            )
        )
        return self._pending.pop(key)


def confirmed_target(step: RoutineApplyStep, revision: int) -> ConfirmedChannelTarget:
    if revision < step.observation.revision:
        raise ValueError("Confirmation revision predates admitted target")
    return ConfirmedChannelTarget(
        step.actuator_id,
        step.controlled_channel,
        step.reaction_id,
        step.configuration_generation_id,
        step.reaction_activation_id,
        step.target_fingerprint,
        step.expected_facets,
        step.observation.epoch_id,
        revision,
        step.hold_duration,
    )
