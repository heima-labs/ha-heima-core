"""Stage a typed future-state fraction target for Layer-3 history reads."""

from collections.abc import Mapping
from dataclasses import dataclass

from ..contracts.fact_value_contract import FactValueContract
from ..contracts.location import Location
from ..contracts.timing import Window
from .fact_consumer_impact import ProducerValueSignature
from .learning_fact_slot import FactSlot, ResolvedFactSlot, resolve_state_fact_slot
from .producer_staging import ComposedFactProducers


@dataclass(frozen=True, slots=True)
class FutureStateFractionOutcome:
    source: FactSlot
    horizon: Window
    qualifying_values: tuple[bool | str, ...]


@dataclass(frozen=True, slots=True, init=False)
class StagedFutureStateFractionOutcome:
    declaration: FutureStateFractionOutcome
    source: ResolvedFactSlot
    value_contract: FactValueContract
    qualifying_values: tuple[bool | str, ...]

    def __init__(self, *args: object, **kwargs: object) -> None:
        raise TypeError("Stage a future fraction outcome before use")


def _qualifying_values(
    values: tuple[bool | str, ...], contract: FactValueContract
) -> tuple[bool | str, ...]:
    if type(values) is not tuple or not values:
        raise ValueError("Future fraction needs a nonempty qualifying tuple")
    if contract.kind == "boolean":
        if any(type(value) is not bool for value in values):
            raise TypeError("Boolean future fraction needs boolean values")
        ordered: tuple[bool | str, ...] = tuple(value for value in (False, True) if value in values)
    elif contract.kind == "categorical":
        if any(type(value) is not str for value in values):
            raise TypeError("Categorical future fraction needs categorical text values")
        vocabulary = contract.vocabulary
        assert vocabulary is not None
        if any(value not in vocabulary for value in values):
            raise ValueError("Future fraction value is not registered in the vocabulary")
        ordered = tuple(value for value in vocabulary if value in values)
    else:
        raise ValueError("Future fraction source needs a closed value vocabulary")
    if len(ordered) != len(values):
        raise ValueError("Future fraction has a duplicate qualifying value")
    return ordered


def stage_future_state_fraction_outcome(
    outcome: FutureStateFractionOutcome,
    producers: ComposedFactProducers,
    signatures: Mapping[tuple[str, Location], ProducerValueSignature],
    *,
    room_ids: frozenset[str],
    zone_ids: frozenset[str],
) -> StagedFutureStateFractionOutcome:
    """Validate one future fraction target without reading or inventing history."""
    if type(outcome) is not FutureStateFractionOutcome:
        raise TypeError("Future fraction staging needs a concrete declaration")
    if type(outcome.horizon) is not Window:
        raise TypeError("Future fraction horizon must be a Window")
    Window(outcome.horizon.seconds)
    source = resolve_state_fact_slot(
        outcome.source, producers, room_ids=room_ids, zone_ids=zone_ids
    )
    signature = signatures.get((source.source.fact_type, source.source.where))
    if type(signature) is not ProducerValueSignature:
        raise ValueError("Future fraction source needs a staged value contract")
    ProducerValueSignature.__post_init__(signature)
    contract = signature.value_contract
    values = _qualifying_values(outcome.qualifying_values, contract)
    staged = object.__new__(StagedFutureStateFractionOutcome)
    object.__setattr__(staged, "declaration", outcome)
    object.__setattr__(staged, "source", source)
    object.__setattr__(staged, "value_contract", contract)
    object.__setattr__(staged, "qualifying_values", values)
    return staged
