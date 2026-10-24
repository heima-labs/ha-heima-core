"""Pure ephemeral dwell and availability-grace decisions for one Fusion rule."""

from dataclasses import dataclass, replace
from math import isfinite

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.fact_state import fact_change_fingerprint
from ..contracts.house_facts import HouseFact
from ..contracts.timing import Window
from .fusion_staging import FusionRule, Stability


@dataclass(frozen=True, slots=True)
class FusionDeadline:
    kind: str
    due_seconds: float
    token: int
    generation_id: str


@dataclass(frozen=True, slots=True)
class FusionStabilityState:
    generation_id: str
    next_token: int = 0
    pending_value: object = None
    pending: FusionDeadline | None = None
    grace: FusionDeadline | None = None


@dataclass(frozen=True, slots=True)
class FusionStabilityDecision:
    state: FusionStabilityState
    commit: HouseFact | None = None
    cancel_token: int | None = None
    arm: FusionDeadline | None = None


def rebase_unaffected_fusion_stability(
    state: FusionStabilityState, new_generation_id: str
) -> FusionStabilityState:
    """Carry one unchanged rule's pending elapsed deadline across a cutover."""
    if type(state) is not FusionStabilityState:
        raise TypeError("Fusion cutover needs a concrete stability state")
    if type(new_generation_id) is not str or not new_generation_id:
        raise ValueError("Fusion cutover needs a nonempty generation id")
    if new_generation_id == state.generation_id:
        raise ValueError("Fusion cutover needs a different generation")
    if state.pending is not None and state.grace is not None:
        raise ValueError("Fusion cannot retain dwell and grace deadlines together")
    for deadline in (state.pending, state.grace):
        if deadline is not None and deadline.generation_id != state.generation_id:
            raise ValueError("Fusion deadline belongs to another generation")
    return FusionStabilityState(
        new_generation_id,
        state.next_token,
        state.pending_value,
        replace(state.pending, generation_id=new_generation_id)
        if state.pending is not None
        else None,
        replace(state.grace, generation_id=new_generation_id) if state.grace is not None else None,
    )


def callback_matches(state: FusionStabilityState, token: int, generation_id: str) -> bool:
    """Check a callback before recomputing inputs from the latest in-memory facts."""
    return state.generation_id == generation_id and any(
        deadline is not None and deadline.token == token
        for deadline in (state.pending, state.grace)
    )


def _window(rule: FusionRule, value: object) -> Window | None:
    stability = rule.stability
    if type(stability) is Window:
        return stability
    if type(stability) is Stability:
        return stability.to_true if value is True else stability.to_false
    return None


def _changed(raw: HouseFact, last: HouseFact | None) -> bool:
    return last is None or fact_change_fingerprint(raw) != fact_change_fingerprint(last)


def _same_value(first: object, second: object) -> bool:
    return canonical_json_bytes(first) == canonical_json_bytes(second)


def advance_fusion_stability(
    rule: FusionRule,
    raw: HouseFact,
    last_committed: HouseFact | None,
    state: FusionStabilityState,
    *,
    now_seconds: float,
    generation_id: str,
    callback_token: int | None = None,
) -> FusionStabilityDecision:
    """Return a commit and deadline changes; caller applies them on its cycle lease."""
    if type(rule) is not FusionRule or type(raw) is not HouseFact:
        raise TypeError("Fusion stability needs a staged rule and built fact")
    if type(state) is not FusionStabilityState or type(generation_id) is not str:
        raise TypeError("Fusion stability needs an immutable generation state")
    if type(now_seconds) not in (int, float) or not isfinite(now_seconds) or now_seconds < 0:
        raise ValueError("Fusion stability needs a finite monotonic instant")
    if raw.fact_type != rule.produces or raw.where != rule.where:
        raise ValueError("Fusion candidate does not match its staged output")
    if last_committed is not None and (
        type(last_committed) is not HouseFact
        or last_committed.fact_type != rule.produces
        or last_committed.where != rule.where
    ):
        raise ValueError("Fusion last committed fact differs from its staged output")
    if state.generation_id != generation_id:
        state = FusionStabilityState(generation_id)
    if callback_token is not None and not callback_matches(state, callback_token, generation_id):
        return FusionStabilityDecision(state)
    cancelled = state.pending.token if state.pending is not None else None
    if not raw.how.available:
        grace_window = (
            rule.stability.unavailable_grace if type(rule.stability) is Stability else None
        )
        if grace_window is not None and last_committed is not None and last_committed.how.available:
            grace = state.grace
            if grace is None:
                token = state.next_token + 1
                grace = FusionDeadline(
                    "grace", now_seconds + grace_window.seconds, token, generation_id
                )
                next_state = FusionStabilityState(generation_id, token, grace=grace)
                return FusionStabilityDecision(next_state, cancel_token=cancelled, arm=grace)
            if now_seconds < grace.due_seconds:
                next_state = FusionStabilityState(generation_id, state.next_token, grace=grace)
                return FusionStabilityDecision(next_state, cancel_token=cancelled)
        grace_cancel = state.grace.token if state.grace is not None else None
        next_state = FusionStabilityState(generation_id, state.next_token)
        return FusionStabilityDecision(
            next_state,
            raw if _changed(raw, last_committed) else None,
            cancel_token=cancelled or grace_cancel,
        )
    grace_cancel = state.grace.token if state.grace is not None else None
    if (
        last_committed is not None
        and last_committed.how.available
        and _same_value(raw.value, last_committed.value)
    ):
        next_state = FusionStabilityState(generation_id, state.next_token)
        return FusionStabilityDecision(
            next_state,
            raw if _changed(raw, last_committed) else None,
            cancel_token=cancelled or grace_cancel,
        )
    window = _window(rule, raw.value)
    if window is None:
        next_state = FusionStabilityState(generation_id, state.next_token)
        return FusionStabilityDecision(next_state, raw, cancel_token=cancelled or grace_cancel)
    pending = state.pending
    if pending is not None and _same_value(raw.value, state.pending_value):
        if now_seconds >= pending.due_seconds:
            next_state = FusionStabilityState(generation_id, state.next_token)
            return FusionStabilityDecision(next_state, raw, cancel_token=pending.token)
        return FusionStabilityDecision(state)
    token = state.next_token + 1
    deadline = FusionDeadline("dwell", now_seconds + window.seconds, token, generation_id)
    next_state = FusionStabilityState(generation_id, token, raw.value, deadline)
    return FusionStabilityDecision(next_state, cancel_token=cancelled or grace_cancel, arm=deadline)
