"""Derive Layer-0 frozen-history reads for one Layer-3 live binding."""

from collections.abc import Mapping
from hashlib import sha256

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.fact_state import state_identity_key
from ..contracts.timing import Window
from .history_view_requirement_staging import (
    BufferStream,
    EventBufferStream,
    HistoryViewRequirement,
    SliceKind,
    StagedHistoryViewRequirement,
    StateBufferStream,
    stage_history_view_requirements,
)
from .learning_causal_aggregate_feature_staging import StagedCausalAggregateFeature
from .learning_causal_sequence_feature_staging import StagedCausalSequenceFeature
from .learning_sample_binding_shape import StagedSampleBindingShape
from .producer_staging import ComposedFactProducers


def _requirement_id(binding_id: str, version: int, feature_name: str) -> str:
    identity = canonical_json_bytes([binding_id, version, feature_name])
    return "layer3.feature." + sha256(identity).hexdigest()


def derive_live_feature_history_requirements(
    binding: StagedSampleBindingShape,
    *,
    producers: ComposedFactProducers,
    retained_horizons: Mapping[BufferStream, Window],
) -> tuple[StagedHistoryViewRequirement, ...]:
    """Stage one bounded history read per live windowed feature.

    This creates metadata only. The runtime barrier still owns a frozen view,
    coverage checks and the same feature resolver for history/live inference.
    """
    if type(binding) is not StagedSampleBindingShape:
        raise TypeError("Live history derivation needs a staged SampleBinding shape")
    if type(producers) is not ComposedFactProducers:
        raise TypeError("Live history derivation needs composed producers")
    if binding.usage != "runtime_resolvable":
        return ()
    requirements: list[HistoryViewRequirement] = []
    expected_owners: list[str] = []
    for feature in binding.features:
        if not isinstance(feature, (StagedCausalAggregateFeature, StagedCausalSequenceFeature)):
            continue
        slot = feature.source.source
        event = producers.event_by_key.get((slot.fact_type, slot.where))
        if event is not None:
            if event.owner_id != feature.source.owner_id:
                raise ValueError("Live feature producer owner changed since binding staging")
            stream: BufferStream = EventBufferStream(slot.fact_type, slot.where)
            slice_kind: SliceKind = "event_occurrences"
        else:
            stream = StateBufferStream(state_identity_key(slot.fact_type, slot.where))
            slice_kind = "state_timeline"
        requirements.append(
            HistoryViewRequirement(
                _requirement_id(binding.binding_id, binding.version, feature.declaration.name),
                stream,
                feature.declaration.window,
                slice_kind,
            )
        )
        expected_owners.append(feature.source.owner_id)
    staged = stage_history_view_requirements(
        tuple(requirements), producers=producers, retained_horizons=retained_horizons
    )
    if any(item.owner_id != owner for item, owner in zip(staged, expected_owners, strict=True)):
        raise ValueError("Live feature producer owner changed since binding staging")
    return staged
