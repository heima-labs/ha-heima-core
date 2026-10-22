"""Frozen Layer-0 §7.4 recovery projection for one evaluation cycle."""

import json
from dataclasses import dataclass
from hashlib import sha256
from typing import Literal

from .canonical_json import canonical_json_bytes
from .instants import EvidenceInstant, parse_instant

type RecoveryState = Literal[
    "normal", "startup_recovery", "power_recovery", "degraded_recovery", "recovery_settling"
]


def _nonempty(value: object, label: str) -> None:
    if type(value) is not str or not value:
        raise ValueError(f"{label} must be nonempty text")
    canonical_json_bytes(value)


def _reject_constant(value: str) -> object:
    raise ValueError(f"Non-JSON constant in recovery target: {value}")


@dataclass(frozen=True, slots=True)
class RecoveryCycleClassification:
    state: RecoveryState
    recovery_episode_id: str | None
    reconciliation_ready: bool

    def __post_init__(self) -> None:
        if self.state not in (
            "normal",
            "startup_recovery",
            "power_recovery",
            "degraded_recovery",
            "recovery_settling",
        ):
            raise ValueError("Unknown recovery state")
        if self.recovery_episode_id is not None:
            _nonempty(self.recovery_episode_id, "Recovery episode id")
        if type(self.reconciliation_ready) is not bool:
            raise TypeError("Reconciliation readiness must be boolean")
        if self.reconciliation_ready and (
            self.state != "normal" or self.recovery_episode_id is None
        ):
            raise ValueError("Reconciliation readiness requires a normal power episode")


@dataclass(frozen=True, slots=True)
class RecoveryFacetBaseline:
    facet: str
    value: str
    captured_at: EvidenceInstant
    authority_kind: Literal["reaction", "direct"]
    reaction_id: str | None
    configuration_generation_id: str | None
    direct_source_kind: Literal["admin_command", "user_response"] | None

    def __post_init__(self) -> None:
        _nonempty(self.facet, "Recovery facet")
        if type(self.value) is not str:
            raise ValueError("Recovery facet value must be canonical JSON text")
        try:
            decoded = json.loads(self.value, parse_constant=_reject_constant)
            canonical = canonical_json_bytes(decoded).decode("utf-8")
        except (ValueError, UnicodeError, json.JSONDecodeError) as error:
            raise ValueError("Recovery facet value must be canonical JSON text") from error
        if canonical != self.value:
            raise ValueError("Recovery facet value must be canonical JSON text")
        parse_instant(self.captured_at)
        if self.authority_kind == "reaction":
            if (
                self.reaction_id is None
                or self.configuration_generation_id is None
                or self.direct_source_kind is not None
            ):
                raise ValueError("Reaction recovery facet needs its exact authority anchor")
            _nonempty(self.reaction_id, "Recovery reaction id")
            _nonempty(self.configuration_generation_id, "Recovery generation id")
        elif self.authority_kind == "direct":
            if (
                self.reaction_id is not None
                or self.configuration_generation_id is not None
                or self.direct_source_kind not in ("admin_command", "user_response")
            ):
                raise ValueError("Direct recovery facet needs its exact authority anchor")
        else:
            raise ValueError("Unknown recovery authority kind")


@dataclass(frozen=True, slots=True)
class RecoveryTargetSnapshot:
    actuator_id: str
    controlled_channel: str
    entity_id: str
    target_contract_id: str
    facets: tuple[RecoveryFacetBaseline, ...]
    policy: Literal["reconcile", "require_confirmation"]
    actuator_configuration_fingerprint: str

    def __post_init__(self) -> None:
        for label, value in (
            ("Actuator id", self.actuator_id),
            ("Controlled channel", self.controlled_channel),
            ("Entity id", self.entity_id),
            ("Target contract id", self.target_contract_id),
            ("Actuator configuration fingerprint", self.actuator_configuration_fingerprint),
        ):
            _nonempty(value, label)
        if type(self.facets) is not tuple or not self.facets:
            raise ValueError("Recovery target needs a nonempty facet tuple")
        if any(type(facet) is not RecoveryFacetBaseline for facet in self.facets):
            raise TypeError("Recovery target needs typed facets")
        for facet in self.facets:
            facet.__post_init__()
        if tuple(facet.facet for facet in self.facets) != tuple(
            sorted({facet.facet for facet in self.facets})
        ):
            raise ValueError("Recovery facets require canonical unique order")
        if self.policy not in ("reconcile", "require_confirmation"):
            raise ValueError("Recovery target has an invalid policy")


def _view_fingerprint(
    state: RecoveryState,
    episode_id: str | None,
    baselines: tuple[RecoveryTargetSnapshot, ...],
) -> str:
    return sha256(canonical_json_bytes([state, episode_id, baselines])).hexdigest()


@dataclass(frozen=True, slots=True)
class FrozenRecoveryView:
    state: RecoveryState
    recovery_episode_id: str | None
    baselines: tuple[RecoveryTargetSnapshot, ...]
    fingerprint: str

    def __post_init__(self) -> None:
        RecoveryCycleClassification(self.state, self.recovery_episode_id, False)
        if type(self.baselines) is not tuple:
            raise TypeError("Recovery view baselines require an immutable tuple")
        if any(type(item) is not RecoveryTargetSnapshot for item in self.baselines):
            raise TypeError("Recovery view needs typed target snapshots")
        for item in self.baselines:
            item.__post_init__()
        keys = tuple((item.actuator_id, item.controlled_channel) for item in self.baselines)
        if keys != tuple(sorted(set(keys))):
            raise ValueError("Recovery baselines require canonical unique channel order")
        if self.baselines and (self.state != "normal" or self.recovery_episode_id is None):
            raise ValueError("Recovery baselines require a normal power episode")
        if self.fingerprint != _view_fingerprint(
            self.state, self.recovery_episode_id, self.baselines
        ):
            raise ValueError("Recovery view fingerprint mismatch")


def freeze_recovery_view(
    decision: RecoveryCycleClassification,
    eligible_baselines: tuple[RecoveryTargetSnapshot, ...],
) -> FrozenRecoveryView:
    """Copy eligible targets only when the current episode can reconcile."""
    if type(decision) is not RecoveryCycleClassification:
        raise TypeError("Recovery view requires its cycle classification")
    decision.__post_init__()
    if type(eligible_baselines) is not tuple:
        raise TypeError("Recovery targets require an immutable tuple")
    baselines = eligible_baselines if decision.reconciliation_ready else ()
    view = FrozenRecoveryView(
        decision.state,
        decision.recovery_episode_id,
        baselines,
        _view_fingerprint(decision.state, decision.recovery_episode_id, baselines),
    )
    view.__post_init__()
    return view
