"""Retain each resolved SampleBinding source use for later learner admission."""

from dataclasses import dataclass
from typing import Literal

from .learning_event_occurrence_anchor_staging import StagedEventOccurrenceAnchor
from .learning_fact_slot import ResolvedFactSlot
from .learning_interval_anchor_staging import StagedIntervalAnchor
from .learning_sample_binding_shape import NoOutcome, StagedSampleBindingShape
from .learning_state_transition_anchor_staging import StagedStateTransitionAnchor

type SourceUseKind = Literal["anchor", "feature", "outcome"]


@dataclass(frozen=True, slots=True)
class SampleSourceUse:
    binding_id: str
    kind: SourceUseKind
    use_id: str
    source: ResolvedFactSlot

    def __post_init__(self) -> None:
        if type(self.binding_id) is not str or not self.binding_id:
            raise ValueError("Sample source use needs a binding id")
        if self.kind not in ("anchor", "feature", "outcome"):
            raise ValueError("Sample source use has an unknown role")
        if type(self.use_id) is not str or not self.use_id:
            raise ValueError("Sample source use needs an id")
        if type(self.source) is not ResolvedFactSlot:
            raise TypeError("Sample source use needs a resolved FactSlot")


def sample_source_uses(shape: StagedSampleBindingShape) -> tuple[SampleSourceUse, ...]:
    """Preserve distinct anchor, named-feature and outcome source references.

    The shape has not passed a learning-family validator. These uses cannot be
    promoted to an authoritative composed consumer inventory until it has.
    """
    if type(shape) is not StagedSampleBindingShape:
        raise TypeError("Sample source export needs a staged binding shape")
    uses: list[SampleSourceUse] = []
    if isinstance(shape.anchor, (StagedStateTransitionAnchor, StagedEventOccurrenceAnchor)):
        uses.append(SampleSourceUse(shape.binding_id, "anchor", "anchor", shape.anchor.source))
    elif type(shape.anchor) is not StagedIntervalAnchor:
        raise TypeError("Sample source export has an unknown anchor")
    for feature in shape.features:
        uses.append(
            SampleSourceUse(shape.binding_id, "feature", feature.declaration.name, feature.source)
        )
    if not isinstance(shape.outcome, NoOutcome):
        uses.append(SampleSourceUse(shape.binding_id, "outcome", "outcome", shape.outcome.source))
    return tuple(uses)
