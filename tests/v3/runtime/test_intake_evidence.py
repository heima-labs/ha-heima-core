"""Complete per-binding availability for one trusted current-cycle HA intake."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.cycle_barrier import CycleInputBarrier
from custom_components.heima.v3.contracts.payloads import MAX_PAYLOAD_BYTES
from custom_components.heima.v3.runtime.intake_evidence import (
    CompleteIntakeEvidence,
    HAIntakeCollector,
)

WHEN = "2026-10-16T10:00:00.000000+00:00"


def collector(bindings=("a", "b")):
    return HAIntakeCollector(cycle_id=6, generation_id="generation", staged_binding_ids=bindings)


def barrier(cycle_id=6, ordinal=1):
    return CycleInputBarrier(cycle_id, WHEN, ordinal)


def test_explicit_unavailable_result_still_completes_current_cycle():
    owner = collector()
    owner.record(cycle_id=6, binding_id="a", available=True)
    owner.record(cycle_id=6, binding_id="b", available=False)
    result = owner.seal(barrier(), source_health_valid=True)
    assert type(result) is CompleteIntakeEvidence
    assert result.barrier == barrier()
    assert result.binding_count == 2
    assert result.generation_id == "generation"
    assert len(result.availability_fingerprint) == 64
    assert not hasattr(result, "raw_values")
    with pytest.raises(RuntimeError, match="sealed"):
        owner.record(cycle_id=6, binding_id="a", available=True)
    with pytest.raises(RuntimeError, match="sealed"):
        owner.seal(barrier(), source_health_valid=True)


@pytest.mark.parametrize(
    "results,health,error",
    [
        (("a",), True, "lacks"),
        ((), True, "lacks"),
        (("a", "b"), False, "invalid"),
    ],
)
def test_missing_result_or_invalid_source_health_cannot_issue_evidence(results, health, error):
    owner = collector()
    for binding_id in results:
        owner.record(cycle_id=6, binding_id=binding_id, available=False)
    with pytest.raises(ValueError, match=error):
        owner.seal(barrier(), source_health_valid=health)
    with pytest.raises(RuntimeError, match="sealed"):
        owner.seal(barrier(), source_health_valid=True)


@pytest.mark.parametrize(
    "cycle_id,binding_id,available,error",
    [
        (7, "a", True, ValueError),
        (6, "other", True, ValueError),
        (6, "a", 1, TypeError),
        (True, "a", True, TypeError),
        (6, "", True, ValueError),
    ],
)
def test_invalid_result_does_not_consume_binding(cycle_id, binding_id, available, error):
    owner = collector()
    with pytest.raises(error):
        owner.record(cycle_id=cycle_id, binding_id=binding_id, available=available)
    owner.record(cycle_id=6, binding_id="a", available=True)
    owner.record(cycle_id=6, binding_id="b", available=False)
    assert owner.seal(barrier(), source_health_valid=True).binding_count == 2


def test_duplicate_result_rejected_even_if_availability_matches():
    owner = collector()
    owner.record(cycle_id=6, binding_id="a", available=False)
    with pytest.raises(ValueError, match="two"):
        owner.record(cycle_id=6, binding_id="a", available=False)
    owner.record(cycle_id=6, binding_id="b", available=True)
    assert owner.seal(barrier(), source_health_valid=True).binding_count == 2


@pytest.mark.parametrize("source_health", [None, 1, "valid"])
def test_health_must_be_a_primitive_boolean(source_health):
    owner = collector(())
    with pytest.raises(TypeError):
        owner.seal(barrier(ordinal=0), source_health_valid=source_health)


def test_empty_staged_generation_still_requires_valid_health_and_cycle():
    owner = collector(())
    result = owner.seal(barrier(ordinal=0), source_health_valid=True)
    assert result.binding_count == 0
    assert result.barrier.max_append_ordinal == 0
    foreign = collector(())
    with pytest.raises(ValueError, match="another cycle"):
        foreign.seal(barrier(cycle_id=7, ordinal=0), source_health_valid=True)


@pytest.mark.parametrize(
    "bindings,error", [(("a", "a"), ValueError), (["a"], TypeError), (("",), ValueError)]
)
def test_invalid_staged_binding_inventory_rejected(bindings, error):
    with pytest.raises(error):
        collector(bindings)


def test_noncanonical_binding_identifier_is_rejected():
    with pytest.raises(ValueError):
        collector(("\ud800",))
    owner = collector(("a",))
    with pytest.raises(ValueError):
        owner.record(cycle_id=6, binding_id="\ud800", available=True)


def test_generation_identifier_projection_size_boundary():
    allowed = MAX_PAYLOAD_BYTES - len(b'{"generation_id":""}')
    HAIntakeCollector(cycle_id=6, generation_id="x" * allowed, staged_binding_ids=())
    with pytest.raises(ValueError):
        HAIntakeCollector(cycle_id=6, generation_id="x" * (allowed + 1), staged_binding_ids=())


def test_direct_evidence_construction_is_rejected():
    with pytest.raises(TypeError):
        CompleteIntakeEvidence()


def test_fingerprint_changes_with_availability_or_intake_position():
    def snapshot(available, ordinal):
        owner = collector(("a",))
        owner.record(cycle_id=6, binding_id="a", available=available)
        return owner.seal(barrier(ordinal=ordinal), source_health_valid=True)

    original = snapshot(True, 1).availability_fingerprint
    assert snapshot(False, 1).availability_fingerprint != original
    assert snapshot(True, 2).availability_fingerprint != original


@settings(max_examples=40, deadline=None)
@given(
    st.dictionaries(st.text(alphabet="abcxyz", min_size=1, max_size=8), st.booleans(), max_size=20)
)
def test_property_order_independence_and_full_membership(values):
    bindings = tuple(values)
    first = collector(bindings)
    second = collector(tuple(reversed(bindings)))
    for binding_id, available in values.items():
        first.record(cycle_id=6, binding_id=binding_id, available=available)
    for binding_id, available in reversed(tuple(values.items())):
        second.record(cycle_id=6, binding_id=binding_id, available=available)
    one = first.seal(barrier(), source_health_valid=True)
    two = second.seal(barrier(), source_health_valid=True)
    assert one.availability_fingerprint == two.availability_fingerprint
    assert one.binding_count == len(values)
