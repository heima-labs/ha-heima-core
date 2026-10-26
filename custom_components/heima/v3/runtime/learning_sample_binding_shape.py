"""Assemble validated Layer-3 declarations before full learner admission."""

from dataclasses import dataclass
from typing import Literal

from ..contracts.canonical_json import canonical_json_bytes
from .learning_asof_feature_staging import StagedAsOfStateFeature
from .learning_causal_aggregate_feature_staging import StagedCausalAggregateFeature
from .learning_causal_sequence_feature_staging import StagedCausalSequenceFeature
from .learning_event_occurrence_anchor_staging import StagedEventOccurrenceAnchor
from .learning_event_window_outcome_staging import StagedEventWindowOutcome
from .learning_future_fraction_outcome_staging import StagedFutureStateFractionOutcome
from .learning_interval_anchor_staging import StagedIntervalAnchor
from .learning_point_outcome_staging import StagedPointOutcome
from .learning_state_transition_anchor_staging import StagedStateTransitionAnchor
from .learning_time_to_event_outcome_staging import StagedTimeToEventOutcome

type StagedAnchor = StagedIntervalAnchor | StagedStateTransitionAnchor | StagedEventOccurrenceAnchor
type StagedFeature = (
    StagedAsOfStateFeature | StagedCausalAggregateFeature | StagedCausalSequenceFeature
)
type StagedOutcome = (
    StagedPointOutcome
    | StagedEventWindowOutcome
    | StagedTimeToEventOutcome
    | StagedFutureStateFractionOutcome
    | "NoOutcome"
)
type BindingUsage = Literal["analysis_only", "runtime_resolvable"]


@dataclass(frozen=True, slots=True)
class NoOutcome:
    """A context-only target; learning-family eligibility is checked later."""


@dataclass(frozen=True, slots=True, init=False)
class StagedSampleBindingShape:
    binding_id: str
    version: int
    anchor: StagedAnchor
    features: tuple[StagedFeature, ...]
    outcome: StagedOutcome
    usage: BindingUsage

    def __init__(self, *args: object, **kwargs: object) -> None:
        raise TypeError("Assemble a staged SampleBinding shape before use")


def assemble_sample_binding_shape(
    *,
    binding_id: str,
    version: int,
    anchor: StagedAnchor,
    features: tuple[StagedFeature, ...],
    outcome: StagedOutcome,
    usage: BindingUsage,
) -> StagedSampleBindingShape:
    """Check cross-declaration rules; do not grant retention or family admission."""
    if type(binding_id) is not str or not binding_id:
        raise ValueError("SampleBinding id must be nonempty text")
    canonical_json_bytes(binding_id)
    if type(version) is not int or version <= 0:
        raise ValueError("SampleBinding version must be a positive integer")
    if type(anchor) not in (
        StagedIntervalAnchor,
        StagedStateTransitionAnchor,
        StagedEventOccurrenceAnchor,
    ):
        raise TypeError("SampleBinding needs a staged anchor")
    if type(features) is not tuple:
        raise TypeError("SampleBinding features need an immutable tuple")
    if type(usage) is not str or usage not in ("analysis_only", "runtime_resolvable"):
        raise ValueError("SampleBinding usage must be analysis_only or runtime_resolvable")
    names: set[str] = set()
    for feature in features:
        if type(feature) not in (
            StagedAsOfStateFeature,
            StagedCausalAggregateFeature,
            StagedCausalSequenceFeature,
        ):
            raise TypeError("SampleBinding needs staged features")
        name = feature.declaration.name
        if name in names:
            raise ValueError("SampleBinding has a duplicate feature name")
        names.add(name)
    if type(outcome) not in (
        StagedPointOutcome,
        StagedEventWindowOutcome,
        StagedTimeToEventOutcome,
        StagedFutureStateFractionOutcome,
        NoOutcome,
    ):
        raise TypeError("SampleBinding needs a staged outcome")
    if (
        type(anchor) in (StagedStateTransitionAnchor, StagedEventOccurrenceAnchor)
        and type(outcome) is StagedPointOutcome
        and outcome.declaration.horizon is None
    ):
        raise ValueError("Transition or event anchor needs a positive PointOutcome horizon")
    result = object.__new__(StagedSampleBindingShape)
    object.__setattr__(result, "binding_id", binding_id)
    object.__setattr__(result, "version", version)
    object.__setattr__(result, "anchor", anchor)
    object.__setattr__(result, "features", features)
    object.__setattr__(result, "outcome", outcome)
    object.__setattr__(result, "usage", usage)
    return result
