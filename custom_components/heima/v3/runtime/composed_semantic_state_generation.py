"""Assemble one complete Layer-2/Layer-4 state producer snapshot."""

from .semantic_state_generation_staging import StagedSemanticStateGeneration
from .state_producers import (
    FixedStateProducerRegistration,
    PreparedStateProducerGeneration,
    VariableRouteStateProducerRegistration,
    prepare_state_producer_generation,
)


def assemble_composed_semantic_state_generation(
    semantic: StagedSemanticStateGeneration,
    layer2_fixed: tuple[FixedStateProducerRegistration, ...],
    *,
    layer2_variable: tuple[VariableRouteStateProducerRegistration, ...] = (),
) -> PreparedStateProducerGeneration:
    """Prepare every exact state claim on one manifest, without activating it.

    The Layer-2 owner supplies trusted fixed and variable registrations. This
    pass checks complete claim coverage and uses the Layer-4 registrations
    already validated against the same composed claim inventory and manifest.
    It cannot authenticate a source or perform the durable cutover.
    """
    if type(semantic) is not StagedSemanticStateGeneration:
        raise TypeError("Composed state assembly needs a staged semantic generation")
    if type(layer2_fixed) is not tuple or type(layer2_variable) is not tuple:
        raise TypeError("Layer-2 registrations need immutable tuples")
    if semantic.producers.composition is not semantic.composition:
        raise ValueError("Semantic ports differ from the composed inventory")
    if tuple(registration.claim for registration in semantic.semantic_registrations) != (
        semantic.semantic_claims
    ):
        raise ValueError("Semantic registration inventory differs from claims")
    for registration in semantic.semantic_registrations:
        if semantic.producers.bind(registration.claim, lambda: None).registration != registration:
            raise ValueError("Semantic registration differs from staged port")

    expected_lower = frozenset(semantic.composition.state_claims) - frozenset(
        semantic.semantic_claims
    )
    registrations: tuple[
        FixedStateProducerRegistration | VariableRouteStateProducerRegistration, ...
    ] = (*layer2_fixed, *layer2_variable)
    for registration in layer2_fixed:
        if type(registration) is not FixedStateProducerRegistration:
            raise TypeError("Layer-2 fixed registrations need concrete records")
        FixedStateProducerRegistration.__post_init__(registration)
    for variable_registration in layer2_variable:
        if type(variable_registration) is not VariableRouteStateProducerRegistration:
            raise TypeError("Layer-2 variable registrations need concrete records")
        VariableRouteStateProducerRegistration.__post_init__(variable_registration)
    if (
        len(registrations) != len(expected_lower)
        or {registration.claim for registration in registrations} != expected_lower
    ):
        raise ValueError("Composed generation needs the exact Layer-2 claim registrations")

    return prepare_state_producer_generation(
        semantic.producers.manifest,
        semantic.composition,
        layer2_fixed + semantic.semantic_registrations,
        variable_registrations=layer2_variable,
    )
