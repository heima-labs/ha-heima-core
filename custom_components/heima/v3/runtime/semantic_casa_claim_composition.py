"""Compose staged casa semantic outputs into the exact Layer-0 producer inventory."""

from ..contracts.fact_types import FactTypeClaim
from .producer_staging import (
    CORE_FACT_TYPE_CLAIMS,
    ComposedFactProducers,
    StaticStateClaim,
    compose_fact_producers,
)
from .semantic_transition_event_declarations import (
    StagedCasaTransitionAdapter,
    casa_transition_event_declarations,
)


def compose_semantic_casa_claims(
    base: ComposedFactProducers,
    adapters: tuple[StagedCasaTransitionAdapter, ...],
    *,
    room_ids: frozenset[str],
    zone_ids: frozenset[str],
) -> ComposedFactProducers:
    """Stage reviewed casa outputs and their events in one producer validation pass.

    The caller must first validate the Layer-4 definitions, bindings, signals and
    transition adapter attachments. This function does not activate a generation.
    """
    if type(base) is not ComposedFactProducers:
        raise TypeError("Semantic composition needs a staged base producer inventory")
    events = casa_transition_event_declarations(adapters)
    states: tuple[StaticStateClaim, ...] = tuple(
        sorted(
            (adapter.state_output for adapter in adapters),
            key=lambda state: (state.fact_type, state.where.key),
        )
    )
    semantic_types = tuple(
        FactTypeClaim(state.fact_type, state.owner_id, "state") for state in states
    ) + tuple(FactTypeClaim(event.fact_type, event.owner_id, "event") for event in events)
    return compose_fact_producers(
        type_claims=tuple(claim for claim in base.type_claims if claim not in CORE_FACT_TYPE_CLAIMS)
        + semantic_types,
        state_claims=base.state_claims + states,
        event_declarations=base.event_claims + events,
        room_ids=room_ids,
        zone_ids=zone_ids,
    )
